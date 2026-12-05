import secrets
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from django.db import transaction

from apps.accounts.models import User
from apps.core.clock import get_now
from apps.cycles.models import Cycle, Obligation
from apps.groups.models import Group, Guarantor, Membership
from apps.money.models import LedgerEntry, Payout, ShortfallCover
from services import audit, ledger

from .rules import CENT, D, RuleViolation, get_rules, q
from .tiers import tier_for_slot


@dataclass(frozen=True)
class PayoutBreakdown:
    gross: Decimal
    premium: Decimal
    holdback: Decimal
    net: Decimal
    release_per_cycle: Decimal  # released after each later on-time contribution


def compute_payout(contribution, n, slot, guaranteed=False, rules=None) -> PayoutBreakdown:
    """Charter 6.4/6.5. holdback = rate * C * (N - slot); early tier pays premium_rate of the pot."""
    from .rules import DEFAULT_RULES
    r = {**DEFAULT_RULES, **(rules or {})}
    c = D(contribution)
    tier = tier_for_slot(slot, n)
    gross = q(c * n)
    premium = q(gross * D(r["premium_rate"])) if tier == "early" else Decimal("0.00")
    rate = D(r["holdback_rates"][tier])
    if rate > D(r["holdback_cap"]):
        raise ValueError("holdback rate above platform cap")
    holdback = Decimal("0.00") if guaranteed else q(rate * c * (n - slot))
    release = Decimal("0.00") if guaranteed else q(rate * c)
    return PayoutBreakdown(gross, premium, holdback, q(gross - premium - holdback), release)


def late_bonus_share(premium_pool, eligible_count: int) -> Decimal:
    """Premium pool split equally among eligible late-tier members (round down; remainder stays in pool)."""
    if eligible_count <= 0:
        return Decimal("0.00")
    return (D(premium_pool) / eligible_count).quantize(CENT, rounding="ROUND_DOWN")


@transaction.atomic
def cover_shortfall(ob: Obligation, allow_payout_claim: bool = False) -> bool:
    """Cover a defaulted obligation in Charter order: holdback -> guarantor -> payout claim."""
    from services import guarantors as guarantor_service

    ob = Obligation.objects.select_for_update().select_related("cycle__group", "membership__user").get(pk=ob.pk)
    if ob.status != Obligation.Status.DEFAULTED:
        return ob.status == Obligation.Status.COVERED

    group = ob.cycle.group
    membership = ob.membership
    now = get_now()
    already = sum((c.amount for c in ob.covers.all()), Decimal("0.00"))
    remaining = q(ob.amount - already)

    if remaining > Decimal("0.00"):
        held = ledger.member_holdback_balance(group, membership)
        from_holdback = min(remaining, held)
        if from_holdback > Decimal("0.00"):
            ShortfallCover.objects.create(
                group=group,
                obligation=ob,
                membership=membership,
                source=ShortfallCover.Source.HOLDBACK,
                amount=from_holdback,
                settled_at=now,
            )
            ledger.record(
                group, LedgerEntry.Kind.COVER, -from_holdback,
                membership=membership, cycle=ob.cycle, key=f"cover:hb:{ob.id}",
            )
            ledger.record(
                group, LedgerEntry.Kind.CONTRIBUTION, from_holdback,
                membership=membership, cycle=ob.cycle, key=f"cover:hb_contrib:{ob.id}",
            )
            remaining = q(remaining - from_holdback)

    if remaining > Decimal("0.00"):
        for g in Guarantor.objects.select_for_update().filter(
            guaranteed_membership=membership, status=Guarantor.Status.ACCEPTED
        ).order_by("accepted_at", "id"):
            if remaining <= Decimal("0.00"):
                break
            avail = guarantor_service.remaining_guarantor_liability(g)
            from_guar = min(remaining, avail)
            if from_guar > Decimal("0.00"):
                ShortfallCover.objects.create(
                    group=group,
                    obligation=ob,
                    membership=membership,
                    guarantor=g,
                    source=ShortfallCover.Source.GUARANTOR,
                    amount=from_guar,
                    settled_at=now,
                )
                ledger.record(
                    group, LedgerEntry.Kind.COVER, from_guar,
                    membership=membership, cycle=ob.cycle, key=f"cover:guar:{ob.id}:{g.id}",
                )
                remaining = q(remaining - from_guar)

    if remaining > Decimal("0.00") and allow_payout_claim:
        already_paid_out = Payout.objects.filter(cycle__group=group, recipient=membership).exists()
        if not already_paid_out:
            ShortfallCover.objects.create(
                group=group,
                obligation=ob,
                membership=membership,
                source=ShortfallCover.Source.PAYOUT_CLAIM,
                amount=remaining,
                settled_at=None,
            )
            remaining = Decimal("0.00")

    if remaining == Decimal("0.00"):
        ob.status = Obligation.Status.COVERED
        ob.save(update_fields=["status"])
        audit.append_event(
            "obligation.covered",
            {"obligation": str(ob.id)},
            actor=membership.user,
            group=group,
        )
        return True
    return False


def _distribute_late_bonuses(group: Group, now) -> None:
    pool = ledger.premium_pool_balance(group)
    if pool <= Decimal("0.00"):
        return
    late_members = list(
        group.memberships.filter(status=Membership.Status.ACTIVE, tier="late").order_by("slot")
    )
    eligible = []
    for m in late_members:
        has_default = (
            Obligation.objects.filter(membership=m, status=Obligation.Status.DEFAULTED).exists()
            or ShortfallCover.objects.filter(membership=m).exists()
        )
        if not has_default:
            eligible.append(m)
    share = late_bonus_share(pool, len(eligible))
    if share <= Decimal("0.00"):
        return
    for m in eligible:
        ledger.record(
            group, LedgerEntry.Kind.BONUS, -share, membership=m, key=f"bonus:{group.id}:{m.id}"
        )
        audit.append_event(
            "bonus.distributed",
            {"membership": str(m.id), "amount": str(share)},
            actor=m.user,
            group=group,
        )


@transaction.atomic
def close_cycle(cycle_id, actor: User | None = None, allow_payout_claim: bool = True) -> Payout:
    cycle = Cycle.objects.select_for_update().select_related("group", "recipient__user").filter(pk=cycle_id).first()
    if not cycle:
        raise RuleViolation("not_found", "Cycle not found.")

    group = Group.objects.select_for_update().get(pk=cycle.group_id)
    if actor is not None and group.organizer_id != actor.id:
        raise RuleViolation("forbidden", "Only the group organizer can close a cycle.")
    if group.status != Group.Status.ACTIVE:
        raise RuleViolation("state", "Group is not active.")

    existing = Payout.objects.filter(cycle=cycle).first()
    if existing:
        return existing
    if cycle.status != Cycle.Status.OPEN:
        raise RuleViolation("state", "Only an open cycle can be closed.")

    obligations = list(cycle.obligations.select_for_update().select_related("membership__user"))
    open_states = {Obligation.Status.SCHEDULED, Obligation.Status.DUE, Obligation.Status.LATE, Obligation.Status.CURE}
    for ob in obligations:
        if ob.status in open_states:
            raise RuleViolation("open_obligations", "All cycle obligations must be paid or defaulted before closing.")
        if ob.status == Obligation.Status.DEFAULTED:
            if not cover_shortfall(ob, allow_payout_claim=allow_payout_claim):
                raise RuleViolation("uncovered_default", "Cycle has uncovered defaulted obligations.")

    recipient = cycle.recipient
    if recipient is None:
        raise RuleViolation("state", "Cycle has no assigned recipient.")

    has_guarantor = Guarantor.objects.filter(
        guaranteed_membership=recipient, status=Guarantor.Status.ACCEPTED
    ).exists()
    breakdown = compute_payout(
        group.contribution, group.member_count, recipient.slot,
        guaranteed=has_guarantor, rules=get_rules(group),
    )
    now = get_now()
    available = q(breakdown.gross - breakdown.premium - breakdown.holdback)

    # Set-off against own future payout: settle any open payout claims or own defaulted obligations.
    setoff = Decimal("0.00")
    open_claims = list(
        ShortfallCover.objects.select_for_update()
        .filter(group=group, membership=recipient, source=ShortfallCover.Source.PAYOUT_CLAIM, settled_at__isnull=True)
        .order_by("created_at", "id")
    )
    for claim in open_claims:
        if available - setoff >= claim.amount:
            setoff = q(setoff + claim.amount)
            claim.settled_at = now
            claim.save(update_fields=["settled_at"])

    own_defaults = list(
        Obligation.objects.select_for_update()
        .filter(cycle__group=group, membership=recipient, status=Obligation.Status.DEFAULTED)
        .order_by("cycle__number")
    )
    for ob in own_defaults:
        if available - setoff >= ob.amount:
            setoff = q(setoff + ob.amount)
            ob.status = Obligation.Status.PAID
            ob.paid_at = now
            ob.save(update_fields=["status", "paid_at"])

    net = q(available - setoff)
    payout = Payout.objects.create(
        cycle=cycle,
        recipient=recipient,
        gross=breakdown.gross,
        premium=breakdown.premium,
        holdback=breakdown.holdback,
        setoff=setoff,
        net=net,
        status=Payout.Status.PAID,
        receipt_no=f"PAY-{cycle.number:02d}-{secrets.token_hex(4).upper()}",
        paid_at=now,
    )

    ledger.record(
        group, LedgerEntry.Kind.PAYOUT, -breakdown.gross,
        membership=recipient, cycle=cycle, key=f"payout:{cycle.id}",
    )
    if breakdown.holdback > Decimal("0.00"):
        ledger.record(
            group, LedgerEntry.Kind.HOLDBACK, breakdown.holdback,
            membership=recipient, cycle=cycle, key=f"holdback:{cycle.id}",
        )
    if breakdown.premium > Decimal("0.00"):
        ledger.record(
            group, LedgerEntry.Kind.PREMIUM, breakdown.premium,
            membership=recipient, cycle=cycle, key=f"premium:{cycle.id}",
        )
    if setoff > Decimal("0.00"):
        ledger.record(
            group, LedgerEntry.Kind.SETOFF, setoff,
            membership=recipient, cycle=cycle, key=f"setoff:{cycle.id}",
        )

    rec_user = User.objects.select_for_update().get(pk=recipient.user_id)
    if rec_user.standing == User.Standing.RESTRICTED and setoff > Decimal("0.00"):
        still_defaulted = Obligation.objects.filter(
            membership__user=rec_user, status=Obligation.Status.DEFAULTED
        ).exists()
        still_claimed = ShortfallCover.objects.filter(
            membership__user=rec_user, source=ShortfallCover.Source.PAYOUT_CLAIM, settled_at__isnull=True
        ).exists()
        if not still_defaulted and not still_claimed:
            rec_user.standing = User.Standing.GOOD
            rec_user.save(update_fields=["standing"])

    cycle.status = Cycle.Status.CLOSED
    cycle.save(update_fields=["status"])

    next_cycle = Cycle.objects.select_for_update().filter(group=group, number=cycle.number + 1).first()
    if next_cycle:
        next_cycle.status = Cycle.Status.OPEN
        next_cycle.save(update_fields=["status"])
    else:
        _distribute_late_bonuses(group, now)
        group.status = Group.Status.COMPLETED
        group.save(update_fields=["status"])
        audit.append_event("group.completed", {"group": str(group.id)}, actor=actor or rec_user, group=group)

    audit.append_event(
        "payout.disbursed",
        {
            "payout": str(payout.id),
            "cycle": cycle.number,
            "gross": str(payout.gross),
            "premium": str(payout.premium),
            "holdback": str(payout.holdback),
            "setoff": str(payout.setoff),
            "net": str(payout.net),
        },
        actor=actor or rec_user,
        group=group,
    )
    return payout


@transaction.atomic
def acknowledge_payout(user: User, payout_id) -> Payout:
    payout = Payout.objects.select_for_update().select_related("cycle__group", "recipient__user").filter(
        pk=payout_id, recipient__user=user
    ).first()
    if not payout:
        raise RuleViolation("not_found", "Payout not found.")
    if payout.status != Payout.Status.PAID:
        raise RuleViolation("state", "Payout is not awaiting receipt acknowledgement.")
    payout.status = Payout.Status.ACKNOWLEDGED
    payout.acknowledged_at = get_now()
    payout.save(update_fields=["status", "acknowledged_at"])
    audit.append_event(
        "payout.acknowledged",
        {"payout": str(payout.id), "cycle": payout.cycle.number},
        actor=user,
        group=payout.cycle.group,
    )
    return payout


@transaction.atomic
def auto_acknowledge_payouts(now=None) -> int:
    now = now or get_now()
    cutoff = now - timedelta(hours=72)
    qs = Payout.objects.select_for_update().select_related("cycle__group", "recipient__user").filter(
        status=Payout.Status.PAID, paid_at__lte=cutoff
    )
    count = 0
    for p in qs:
        p.status = Payout.Status.AUTO_ACKNOWLEDGED
        p.acknowledged_at = now
        p.save(update_fields=["status", "acknowledged_at"])
        audit.append_event(
            "payout.auto_acknowledged",
            {"payout": str(p.id), "cycle": p.cycle.number},
            group=p.cycle.group,
        )
        count += 1
    return count
