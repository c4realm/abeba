"""Disputes, hardship extensions, notices, and admin governance actions."""
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction

from apps.accounts.models import User
from apps.core.clock import get_now
from apps.cycles.models import Cycle, Dispute, Notice, Obligation
from apps.groups.models import Group
from services import audit
from services.rules import RuleViolation

DISPUTABLE_STATUSES = (Obligation.Status.DUE, Obligation.Status.LATE, Obligation.Status.CURE)
EXTENDABLE_STATUSES = (Obligation.Status.SCHEDULED, Obligation.Status.DUE, Obligation.Status.LATE)
MAX_EXTENSION_DAYS = 3


def emit_notice(
    user, group, obligation, kind: str, title: str, body: str, dedup_key: str, send_email: bool = False
) -> bool:
    """Create an idempotent in-app Notice and optionally email verified users."""
    if Notice.objects.filter(dedup_key=dedup_key).exists():
        return False
    Notice.objects.create(
        user=user,
        group=group,
        obligation=obligation,
        kind=kind,
        title=title,
        body=body,
        dedup_key=dedup_key,
    )
    if send_email and user.email and user.email_verified_at is not None:
        send_mail(
            subject=title,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=True,
        )
    return True


@transaction.atomic
def open_dispute(user: User, obligation_id, reason: str) -> Dispute:
    ob = (
        Obligation.objects.select_for_update()
        .select_related("cycle__group", "membership")
        .filter(pk=obligation_id, membership__user=user)
        .first()
    )
    if not ob:
        raise RuleViolation("not_found", "Obligation not found.")
    if ob.cycle.group.status != Group.Status.ACTIVE:
        raise RuleViolation("state", "Disputes can only be opened on active groups.")
    if ob.status not in DISPUTABLE_STATUSES:
        raise RuleViolation("state", "Cannot open a dispute in this obligation state.")
    if Dispute.objects.filter(obligation=ob, status=Dispute.Status.OPEN).exists():
        raise RuleViolation("duplicate", "An open dispute already exists for this obligation.")

    dispute = Dispute.objects.create(
        group=ob.cycle.group,
        obligation=ob,
        opened_by=user,
        reason=reason,
    )
    ob.dispute_open = True
    ob.save(update_fields=["dispute_open"])
    audit.append_event(
        "dispute.opened",
        {"dispute": str(dispute.id), "obligation": str(ob.id)},
        actor=user,
        group=ob.cycle.group,
    )
    return dispute


@transaction.atomic
def resolve_dispute(admin_user: User, dispute_id, outcome: str, resolution_note: str) -> Dispute:
    if admin_user.role != User.Role.ADMIN:
        raise RuleViolation("forbidden", "Only platform admins can resolve disputes.")
    if outcome not in (Dispute.Status.RESOLVED, Dispute.Status.REJECTED):
        raise RuleViolation("invalid_outcome", "Outcome must be resolved or rejected.")

    dispute = Dispute.objects.select_for_update().select_related("obligation", "group").filter(pk=dispute_id).first()
    if not dispute:
        raise RuleViolation("not_found", "Dispute not found.")
    if dispute.status != Dispute.Status.OPEN:
        raise RuleViolation("state", "Dispute is already closed.")

    now = get_now()
    dispute.status = outcome
    dispute.resolution_note = resolution_note
    dispute.resolved_by = admin_user
    dispute.resolved_at = now
    dispute.save(update_fields=["status", "resolution_note", "resolved_by", "resolved_at"])

    ob = Obligation.objects.select_for_update().get(pk=dispute.obligation_id)
    if not Dispute.objects.filter(obligation=ob, status=Dispute.Status.OPEN).exists():
        ob.dispute_open = False
        ob.save(update_fields=["dispute_open"])

    audit.append_event(
        "dispute.resolved",
        {"dispute": str(dispute.id), "outcome": outcome, "reason": resolution_note},
        actor=admin_user,
        group=dispute.group,
    )
    return dispute


@transaction.atomic
def grant_hardship_extension(actor: User, obligation_id, days: int) -> Obligation:
    ob = (
        Obligation.objects.select_for_update()
        .select_related("cycle__group")
        .filter(pk=obligation_id)
        .first()
    )
    if not ob or ob.cycle.group.organizer_id != actor.id:
        raise RuleViolation("forbidden" if ob else "not_found", "Only the organizer can grant hardship extensions.")
    if ob.cycle.group.status != Group.Status.ACTIVE:
        raise RuleViolation("state", "Group is not active.")
    if ob.status not in EXTENDABLE_STATUSES:
        raise RuleViolation("state", "Hardship extensions can only be granted before the cure stage.")
    if days < 1 or ob.extension_days + days > MAX_EXTENSION_DAYS:
        raise RuleViolation("limit", f"Total hardship extension cannot exceed {MAX_EXTENSION_DAYS} days.")

    ob.extension_days += days
    ob.save(update_fields=["extension_days"])
    audit.append_event(
        "obligation.hardship_extended",
        {"obligation": str(ob.id), "days": days, "total_extension_days": ob.extension_days},
        actor=actor,
        group=ob.cycle.group,
    )
    return ob


@transaction.atomic
def mark_notice_read(user: User, notice_id) -> Notice:
    notice = Notice.objects.select_for_update().filter(pk=notice_id, user=user).first()
    if not notice:
        raise RuleViolation("not_found", "Notice not found.")
    if notice.read_at is None:
        notice.read_at = get_now()
        notice.save(update_fields=["read_at"])
    return notice


@transaction.atomic
def admin_set_standing(admin_user: User, target_user_id, standing: str, reason: str, ip_address=None) -> User:
    if admin_user.role != User.Role.ADMIN:
        raise RuleViolation("forbidden", "Admin role required.")
    if standing not in User.Standing.values:
        raise RuleViolation("invalid", "Invalid standing value.")

    target = User.objects.select_for_update().filter(pk=target_user_id).first()
    if not target:
        raise RuleViolation("not_found", "User not found.")
    if target.id == admin_user.id and standing != User.Standing.GOOD:
        raise RuleViolation("forbidden", "Cannot suspend your own admin account.")

    prev = target.standing
    target.standing = standing
    target.save(update_fields=["standing"])
    audit.append_event(
        "admin.user_standing",
        {"target_user": str(target.id), "from": prev, "to": standing, "reason": reason},
        actor=admin_user,
    )
    audit.log_security_event(
        "admin.user_standing",
        actor=admin_user,
        ip_address=ip_address,
        detail={"target_user": str(target.id), "from": prev, "to": standing, "reason": reason},
    )
    return target


@transaction.atomic
def admin_dissolve_group(admin_user: User, group_id, reason: str, ip_address=None) -> Group:
    if admin_user.role != User.Role.ADMIN:
        raise RuleViolation("forbidden", "Admin role required.")

    group = Group.objects.select_for_update().filter(pk=group_id).first()
    if not group:
        raise RuleViolation("not_found", "Group not found.")
    if group.status in (Group.Status.COMPLETED, Group.Status.DISSOLVED):
        raise RuleViolation("state", "Group is already completed or dissolved.")

    prev = group.status
    group.status = Group.Status.DISSOLVED
    group.save(update_fields=["status"])
    Cycle.objects.filter(group=group).exclude(status=Cycle.Status.CLOSED).update(status=Cycle.Status.CLOSED)
    audit.append_event(
        "admin.group_dissolved",
        {"group": str(group.id), "from": prev, "reason": reason},
        actor=admin_user,
        group=group,
    )
    audit.log_security_event(
        "admin.group_dissolved",
        actor=admin_user,
        ip_address=ip_address,
        detail={"group": str(group.id), "reason": reason},
    )
    return group
