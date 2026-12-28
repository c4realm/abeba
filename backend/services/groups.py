"""Group rules (Charter 6.1 and 6.2). Views call these functions; the rules live here, not in the views."""
import calendar
import hashlib
import secrets
from datetime import date, timedelta

from django.db import transaction

from apps.accounts.models import User
from apps.core.clock import get_now
from apps.cycles.models import Cycle, Obligation
from apps.groups.models import Group, GroupTerms, Membership
from services import accounts as account_service
from services import audit, tiers
from services.rules import ADDIS, DEFAULT_RULES, RuleViolation

OPEN_STATUSES = ("draft", "recruiting", "locked", "active")
APPROVED_OR_ACTIVE = (Membership.Status.APPROVED, Membership.Status.ACTIVE)
NEW_ORGANIZER_MAX_MEMBERS = 10
NEW_ORGANIZER_MAX_OPEN_GROUPS = 3


def terms_hash(terms: dict) -> str:
    """Fingerprint of the rules. Members will accept this exact hash, so the rules cannot change silently."""
    return hashlib.sha256(audit.canonical(terms).encode()).hexdigest()


def add_cycle_period(d: date, frequency: str, steps: int) -> date:
    """Advance `d` by `steps` cycle periods according to group frequency."""
    if frequency == "weekly":
        return d + timedelta(days=7 * steps)
    if frequency == "biweekly":
        return d + timedelta(days=14 * steps)
    if frequency == "monthly":
        total_months = (d.month - 1) + steps
        year = d.year + total_months // 12
        month = (total_months % 12) + 1
        day = min(d.day, calendar.monthrange(year, month)[1])
        return date(year, month, day)
    raise ValueError(f"Unsupported frequency: {frequency}")


def _require_organizer(group: Group, actor: User) -> None:
    if group.organizer_id != actor.id:
        raise RuleViolation("forbidden", "Only the group organizer can perform this action.")


def _require_eligible_participant(user: User, group: Group, student_id: str | None = None) -> None:
    if user.standing != User.Standing.GOOD:
        raise RuleViolation("restricted", "Your account standing does not allow this action.")
    if user.email_verified_at is None:
        raise RuleViolation("eligibility", "A verified email address is required.")
    if not account_service.is_adult(user.birth_date):
        raise RuleViolation("eligibility", "Members must be at least 18 years old.")
    if group.student_only:
        sid = student_id or user.student_id
        if not sid:
            raise RuleViolation("eligibility", "A valid student ID is required for student-only groups.")
        try:
            account_service.verify_student_record(user, sid)
        except account_service.AccountRuleError as err:
            raise RuleViolation("eligibility", err.message) from err
        if user.student_id != sid:
            user.student_id = sid
            user.save(update_fields=["student_id"])


def _lottery_shuffle(items: list[int], seed: str) -> list[int]:
    """Deterministic Fisher-Yates shuffle keyed by SHA-256(seed, index) for auditable lottery replay."""
    pool = list(items)
    for i in range(len(pool) - 1, 0, -1):
        digest = hashlib.sha256(f"{seed}:{i}".encode()).digest()
        j = int.from_bytes(digest[:8], "big") % (i + 1)
        pool[i], pool[j] = pool[j], pool[i]
    return pool


def verify_lottery_draw(group: Group) -> dict:
    """Independently verify that a locked/active lottery group's slot draw matches its logged seed."""
    from apps.audit.models import AuditEvent

    if group.payout_model != Group.PayoutModel.LOTTERY:
        return {"applicable": False, "verified": False, "reason": "Group uses rotational payout order."}
    if not group.lottery_seed:
        return {"applicable": True, "verified": False, "reason": "Lottery has not been drawn yet."}

    draw_event = AuditEvent.objects.filter(group_id=group.id, action="group.lottery_drawn").order_by("seq").first()
    memberships = list(
        group.memberships.filter(slot__isnull=False).order_by("accepted_at", "id")
    )
    slots = [m.slot for m in memberships]
    has_duplicates = len(slots) != len(set(slots))
    replayed = _lottery_shuffle(list(range(1, group.member_count + 1)), group.lottery_seed)
    actual_map = {str(m.id): m.slot for m in memberships}
    recorded_map = draw_event.payload.get("assignments", {}) if draw_event else {}
    replayed_map = (
        {str(m.id): slot for m, slot in zip(memberships, replayed, strict=True)}
        if len(memberships) == len(replayed)
        else {}
    )
    matches_event = bool(draw_event) and recorded_map == actual_map
    matches_replay = (
        sorted(replayed) == list(range(1, group.member_count + 1))
        and replayed_map == actual_map
    )
    return {
        "applicable": True,
        "verified": (not has_duplicates) and matches_event and matches_replay,
        "lottery_seed": group.lottery_seed,
        "draw_event_seq": draw_event.seq if draw_event else None,
        "draw_event_hash": draw_event.hash if draw_event else None,
        "member_count": group.member_count,
        "has_duplicate_slots": has_duplicates,
        "matches_audit_record": matches_event,
        "matches_seed_replay": matches_replay,
    }


@transaction.atomic
def create_group(
    organizer,
    name,
    member_count,
    contribution,
    frequency,
    student_only: bool = False,
    payout_model: str = Group.PayoutModel.ROTATIONAL,
) -> Group:
    # Lock the organizer's row so two simultaneous requests cannot both slip past the group limit.
    organizer = User.objects.select_for_update().get(pk=organizer.pk)

    if payout_model not in Group.PayoutModel.values:
        raise RuleViolation("invalid_payout_model", "Unsupported payout model.")

    if organizer.standing != User.Standing.GOOD:
        raise RuleViolation("restricted", "Your account is restricted and cannot organize groups.")

    organized = Group.objects.filter(organizer=organizer)
    if not organized.filter(status=Group.Status.COMPLETED).exists():  # a "new" organizer
        if member_count > NEW_ORGANIZER_MAX_MEMBERS:
            raise RuleViolation(
                "limit", f"New organizers can create groups of up to {NEW_ORGANIZER_MAX_MEMBERS} members.")
        if organized.filter(status__in=OPEN_STATUSES).count() >= NEW_ORGANIZER_MAX_OPEN_GROUPS:
            raise RuleViolation(
                "limit", f"New organizers can have up to {NEW_ORGANIZER_MAX_OPEN_GROUPS} open groups.")

    group = Group.objects.create(
        organizer=organizer,
        name=name,
        member_count=member_count,
        contribution=contribution,
        frequency=frequency,
        payout_model=payout_model,
        student_only=student_only,
    )
    terms = {
        "member_count": member_count,
        "contribution": str(contribution),
        "frequency": frequency,
        "payout_model": group.payout_model,
        "student_only": student_only,
        **DEFAULT_RULES,
    }
    digest = terms_hash(terms)
    GroupTerms.objects.create(group=group, version=1, terms_json=terms, terms_hash=digest)
    Membership.objects.create(group=group, user=organizer, status=Membership.Status.APPROVED)
    audit.append_event("group.created", {"group": str(group.id), "terms_hash": digest},
                       actor=organizer, group=group)
    return group


@transaction.atomic
def open_recruiting(group: Group, actor: User) -> Group:
    group = Group.objects.select_for_update().get(pk=group.pk)
    _require_organizer(group, actor)
    if actor.standing != User.Standing.GOOD:
        raise RuleViolation("restricted", "Your account is restricted and cannot open recruiting.")
    if group.status != Group.Status.DRAFT:
        raise RuleViolation("state", "Only draft groups can open recruiting.")
    group.status = Group.Status.RECRUITING
    group.save(update_fields=["status"])
    audit.append_event("group.recruiting", {"group": str(group.id)}, actor=actor, group=group)
    return group


@transaction.atomic
def join_group(user: User, invite_code: str, tier_request: str = "", student_id: str = "") -> Membership:
    group = Group.objects.select_for_update().filter(invite_code=invite_code).first()
    if not group:
        raise RuleViolation("not_found", "Invalid invite code.")
    user = User.objects.select_for_update().get(pk=user.pk)
    _require_eligible_participant(user, group, student_id=student_id or None)

    if group.status != Group.Status.RECRUITING:
        raise RuleViolation("state", "This group is not currently recruiting.")

    existing = Membership.objects.filter(group=group, user=user).first()
    if existing:
        if existing.status in (Membership.Status.PENDING, Membership.Status.APPROVED, Membership.Status.ACTIVE):
            raise RuleViolation("duplicate", "You are already a member or applicant in this group.")
        if existing.status == Membership.Status.REPLACED:
            raise RuleViolation("eligibility", "Replaced members cannot rejoin this group.")

    approved_count = group.memberships.filter(status__in=APPROVED_OR_ACTIVE).count()
    if approved_count >= group.member_count:
        raise RuleViolation("full", "This group is already full.")

    if existing and existing.status == Membership.Status.REMOVED:
        existing.status = Membership.Status.PENDING
        existing.tier_request = tier_request
        existing.tier = ""
        existing.slot = None
        existing.accepted_terms_hash = ""
        existing.accepted_at = None
        existing.save()
        membership = existing
    else:
        membership = Membership.objects.create(
            group=group, user=user, status=Membership.Status.PENDING, tier_request=tier_request
        )

    audit.append_event(
        "membership.requested",
        {"membership": str(membership.id), "tier_request": tier_request},
        actor=user,
        group=group,
    )
    return membership


@transaction.atomic
def approve_member(
    group: Group, actor: User, membership_id, tier: str | None = None, slot: int | None = None
) -> Membership:
    group = Group.objects.select_for_update().get(pk=group.pk)
    _require_organizer(group, actor)
    if group.status not in (Group.Status.DRAFT, Group.Status.RECRUITING):
        raise RuleViolation("state", "Members can only be approved before the group is locked.")

    membership = Membership.objects.select_for_update().select_related("user").filter(
        pk=membership_id, group=group
    ).first()
    if not membership:
        raise RuleViolation("not_found", "Membership not found.")
    if membership.status not in (Membership.Status.PENDING, Membership.Status.APPROVED):
        raise RuleViolation("state", "Only pending or approved memberships can be updated.")

    if membership.status == Membership.Status.PENDING:
        approved_count = group.memberships.filter(status__in=APPROVED_OR_ACTIVE).count()
        if approved_count >= group.member_count:
            raise RuleViolation("full", "Group has reached maximum member count.")

    taken = set(
        group.memberships.filter(status__in=APPROVED_OR_ACTIVE, slot__isnull=False)
        .exclude(pk=membership.pk)
        .values_list("slot", flat=True)
    )
    if slot is not None:
        if not 1 <= slot <= group.member_count:
            raise RuleViolation("slot_invalid", "Slot is out of range for this group.")
        if slot in taken:
            raise RuleViolation("slot_taken", "That slot is already assigned.")
        membership.slot = slot
        membership.tier = tiers.tier_for_slot(slot, group.member_count)
    else:
        desired_tier = tier or ("" if group.payout_model == Group.PayoutModel.LOTTERY else membership.tier_request)
        if desired_tier:
            assigned = tiers.assign_slot(taken, desired_tier, group.member_count)
            if assigned is None and tier:
                raise RuleViolation("slot_taken", f"No free slots left in {desired_tier} tier.")
            if assigned is not None:
                membership.slot = assigned
                membership.tier = tiers.tier_for_slot(assigned, group.member_count)

    membership.status = Membership.Status.APPROVED
    membership.save()
    audit.append_event(
        "membership.approved",
        {"membership": str(membership.id), "slot": membership.slot, "tier": membership.tier},
        actor=actor,
        group=group,
    )
    return membership


@transaction.atomic
def remove_member(group: Group, actor: User, membership_id) -> Membership:
    group = Group.objects.select_for_update().get(pk=group.pk)
    _require_organizer(group, actor)
    if group.status not in (Group.Status.DRAFT, Group.Status.RECRUITING):
        raise RuleViolation("state", "Members can only be removed before the group is locked.")

    membership = Membership.objects.select_for_update().filter(pk=membership_id, group=group).first()
    if not membership:
        raise RuleViolation("not_found", "Membership not found.")
    if membership.user_id == group.organizer_id:
        raise RuleViolation("forbidden", "The organizer cannot be removed from their own group.")
    if membership.status not in (Membership.Status.PENDING, Membership.Status.APPROVED):
        raise RuleViolation("state", "Membership cannot be removed in its current state.")

    membership.status = Membership.Status.REMOVED
    membership.slot = None
    membership.tier = ""
    membership.accepted_terms_hash = ""
    membership.accepted_at = None
    membership.save()
    audit.append_event("membership.removed", {"membership": str(membership.id)}, actor=actor, group=group)
    return membership


@transaction.atomic
def accept_terms(group: Group, user: User, digest: str) -> Membership:
    group = Group.objects.select_for_update().get(pk=group.pk)
    user = User.objects.select_for_update().get(pk=user.pk)
    _require_eligible_participant(user, group)

    if group.status not in (Group.Status.DRAFT, Group.Status.RECRUITING):
        raise RuleViolation("state", "Terms can only be accepted before the group is locked.")

    membership = Membership.objects.select_for_update().filter(
        group=group, user=user, status=Membership.Status.APPROVED
    ).first()
    if not membership:
        raise RuleViolation("state", "You must be an approved member to accept terms.")

    terms = group.terms.order_by("-version").first()
    if not terms or digest != terms.terms_hash:
        raise RuleViolation("terms_mismatch", "Submitted terms hash does not match the current group terms.")

    membership.accepted_terms_hash = digest
    membership.accepted_at = get_now()
    membership.save(update_fields=["accepted_terms_hash", "accepted_at"])
    audit.append_event(
        "membership.terms_accepted",
        {"membership": str(membership.id), "terms_hash": digest},
        actor=user,
        group=group,
    )
    return membership


@transaction.atomic
def lock_group(group: Group, actor: User) -> Group:
    group = Group.objects.select_for_update().get(pk=group.pk)
    _require_organizer(group, actor)
    if group.status != Group.Status.RECRUITING:
        raise RuleViolation("state", "Only a recruiting group can be locked.")

    approved = list(
        group.memberships.select_for_update()
        .select_related("user")
        .filter(status=Membership.Status.APPROVED)
        .order_by("accepted_at", "id")
    )
    if len(approved) != group.member_count:
        raise RuleViolation(
            "incomplete",
            f"Group needs exactly {group.member_count} approved members before locking (has {len(approved)}).",
        )

    terms = group.terms.order_by("-version").first()
    if not terms:
        raise RuleViolation("state", "Group terms are missing.")

    for m in approved:
        _require_eligible_participant(m.user, group)
        if m.accepted_terms_hash != terms.terms_hash or m.accepted_at is None:
            raise RuleViolation("terms_unaccepted", "Every approved member must accept the current terms before lock.")

    taken = {m.slot for m in approved if m.slot is not None}
    unassigned = [m for m in approved if m.slot is None]

    if group.payout_model == Group.PayoutModel.LOTTERY and not group.lottery_seed:
        group.lottery_seed = secrets.token_hex(16)
        remaining_slots = [s for s in range(1, group.member_count + 1) if s not in taken]
        drawn = _lottery_shuffle(remaining_slots, group.lottery_seed)
        assignments = {}
        for m, slot in zip(unassigned, drawn, strict=True):
            m.slot = slot
            m.tier = tiers.tier_for_slot(slot, group.member_count)
            m.save(update_fields=["slot", "tier"])
            assignments[str(m.id)] = slot
        audit.append_event(
            "group.lottery_drawn",
            {"group": str(group.id), "lottery_seed": group.lottery_seed, "assignments": assignments},
            actor=actor,
            group=group,
        )
    else:
        for m in unassigned:
            slot = None
            if m.tier_request in ("early", "middle", "late"):
                slot = tiers.assign_slot(taken, m.tier_request, group.member_count)
            if slot is None:
                slot = next(s for s in range(1, group.member_count + 1) if s not in taken)
            taken.add(slot)
            m.slot = slot
            m.tier = tiers.tier_for_slot(slot, group.member_count)
            m.save(update_fields=["slot", "tier"])

    for m in approved:
        if not m.tier and m.slot is not None:
            m.tier = tiers.tier_for_slot(m.slot, group.member_count)
            m.save(update_fields=["tier"])

    terms.frozen_at = get_now()
    terms.save(update_fields=["frozen_at"])
    group.status = Group.Status.LOCKED
    group.save(update_fields=["status", "lottery_seed"])
    audit.append_event(
        "group.locked",
        {"group": str(group.id), "terms_hash": terms.terms_hash, "lottery_seed": group.lottery_seed},
        actor=actor,
        group=group,
    )
    return group


@transaction.atomic
def start_group(group: Group, actor: User, first_due_date: date | None = None) -> Group:
    group = Group.objects.select_for_update().get(pk=group.pk)
    _require_organizer(group, actor)
    if group.status != Group.Status.LOCKED:
        raise RuleViolation("state", "Only a locked group can be started.")

    today_addis = get_now().astimezone(ADDIS).date()
    first_due = first_due_date or add_cycle_period(today_addis, group.frequency, 1)
    if first_due < today_addis:
        raise RuleViolation("date_invalid", "Start date cannot be in the past.")

    memberships = list(
        group.memberships.select_for_update().filter(status=Membership.Status.APPROVED).order_by("slot")
    )
    if len(memberships) != group.member_count:
        raise RuleViolation("state", "Invalid roster size.")

    for m in memberships:
        m.status = Membership.Status.ACTIVE
        m.save(update_fields=["status"])

    slot_map = {m.slot: m for m in memberships}
    cycles = []
    for num in range(1, group.member_count + 1):
        due = add_cycle_period(first_due, group.frequency, num - 1)
        c_status = Cycle.Status.OPEN if num == 1 else Cycle.Status.SCHEDULED
        cycles.append(
            Cycle.objects.create(
                group=group,
                number=num,
                due_date=due,
                status=c_status,
                recipient=slot_map[num],
            )
        )

    obligations = []
    for c in cycles:
        ob_status = (
            Obligation.Status.DUE if (c.number == 1 and c.due_date == today_addis) else Obligation.Status.SCHEDULED
        )
        for m in memberships:
            obligations.append(
                Obligation(cycle=c, membership=m, amount=group.contribution, status=ob_status)
            )
    Obligation.objects.bulk_create(obligations)

    group.start_date = first_due
    group.status = Group.Status.ACTIVE
    group.save(update_fields=["start_date", "status"])
    audit.append_event(
        "group.started",
        {"group": str(group.id), "start_date": first_due.isoformat(), "cycles": len(cycles)},
        actor=actor,
        group=group,
    )
    return group
