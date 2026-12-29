"""Private group communications with strict server-side group authorization & moderation."""
from django.db import transaction

from apps.accounts.models import User
from apps.core.clock import get_now
from apps.groups.models import Group, GroupMessage, Membership, MessageReport
from services import audit
from services.rules import RuleViolation

ACTIVE_OR_MEMBER = (Membership.Status.PENDING, Membership.Status.APPROVED, Membership.Status.ACTIVE)


def _require_group_participant(group: Group, user: User) -> None:
    if user.role in (User.Role.ADMIN, User.Role.COMPLIANCE, User.Role.SUPPORT):
        return
    if group.organizer_id == user.id:
        return
    is_member = Membership.objects.filter(
        group=group, user=user, status__in=ACTIVE_OR_MEMBER
    ).exists()
    if not is_member:
        raise RuleViolation("forbidden", "You do not have access to this group's messages.")


def list_messages(group: Group, user: User):
    _require_group_participant(group, user)
    return (
        GroupMessage.objects.filter(group=group, is_removed=False)
        .select_related("sender")
        .order_by("created_at")
    )


@transaction.atomic
def post_message(group: Group, user: User, body: str, is_announcement: bool = False) -> GroupMessage:
    _require_group_participant(group, user)
    cleaned = body.strip()
    if not cleaned:
        raise RuleViolation("invalid_message", "Message cannot be empty.")
    if len(cleaned) > 2000:
        raise RuleViolation("invalid_message", "Message exceeds 2000 character limit.")
    if is_announcement and group.organizer_id != user.id:
        raise RuleViolation("forbidden", "Only the group organizer can post announcements.")

    msg = GroupMessage.objects.create(
        group=group,
        sender=user,
        body=cleaned,
        is_announcement=is_announcement,
    )
    audit.append_event(
        "group.message_posted",
        {"message_id": str(msg.id), "is_announcement": is_announcement},
        actor=user,
        group=group,
    )
    return msg


@transaction.atomic
def report_message(group: Group, user: User, message_id, reason: str) -> MessageReport:
    _require_group_participant(group, user)
    msg = GroupMessage.objects.filter(pk=message_id, group=group, is_removed=False).first()
    if not msg:
        raise RuleViolation("not_found", "Message not found in this group.")
    cleaned = reason.strip()
    if len(cleaned) < 5:
        raise RuleViolation("invalid_reason", "Please give a short reason for reporting this message.")
    existing = MessageReport.objects.filter(message=msg, reported_by=user).first()
    if existing:
        return existing
    report = MessageReport.objects.create(message=msg, reported_by=user, reason=cleaned[:500])
    audit.append_event(
        "group.message_reported",
        {"message_id": str(msg.id), "report_id": str(report.id)},
        actor=user,
        group=group,
    )
    return report


@transaction.atomic
def review_report(admin_user: User, report_id, status: str, resolution_note: str, remove_message: bool = False):
    if status not in (MessageReport.Status.REVIEWED, MessageReport.Status.DISMISSED):
        raise RuleViolation("invalid_status", "Invalid report resolution status.")
    report = MessageReport.objects.select_for_update().select_related("message__group").filter(pk=report_id).first()
    if not report:
        raise RuleViolation("not_found", "Report not found.")
    report.status = status
    report.resolution_note = resolution_note.strip()[:500]
    report.reviewed_by = admin_user
    report.reviewed_at = get_now()
    report.save(update_fields=["status", "resolution_note", "reviewed_by", "reviewed_at"])
    if remove_message:
        report.message.is_removed = True
        report.message.save(update_fields=["is_removed"])
    audit.append_event(
        "admin.message_report_reviewed",
        {"report_id": str(report.id), "status": status, "removed": remove_message},
        actor=admin_user,
        group=report.message.group,
    )
    return report
