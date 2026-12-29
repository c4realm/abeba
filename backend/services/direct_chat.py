"""Private 1-on-1 direct chat and chat unread notification counts."""
from django.db import transaction
from django.db.models import Q

from apps.accounts.models import User
from apps.core.clock import get_now
from apps.groups.models import DirectMessage, Group, GroupMessage, GroupMessageRead, Membership
from services import audit
from services.rules import RuleViolation

MEMBER_STATUSES = (Membership.Status.PENDING, Membership.Status.APPROVED, Membership.Status.ACTIVE)


def _user_group_ids(user: User) -> set:
    org_ids = set(Group.objects.filter(organizer=user).values_list("id", flat=True))
    mem_ids = set(
        Membership.objects.filter(user=user, status__in=MEMBER_STATUSES).values_list("group_id", flat=True)
    )
    return org_ids | mem_ids


def can_direct_message(user: User, peer: User) -> bool:
    if user.id == peer.id:
        return False
    if user.role in (User.Role.ADMIN, User.Role.SUPPORT) or peer.role in (User.Role.ADMIN, User.Role.SUPPORT):
        return True
    return bool(_user_group_ids(user) & _user_group_ids(peer))


def list_contacts(user: User) -> list[dict]:
    """Return peers who share at least one Equb group with `user`, plus existing DM threads."""
    my_groups = _user_group_ids(user)
    peer_ids = set(
        Membership.objects.filter(group_id__in=my_groups, status__in=MEMBER_STATUSES)
        .exclude(user=user)
        .values_list("user_id", flat=True)
    )
    peer_ids |= set(
        Group.objects.filter(id__in=my_groups).exclude(organizer=user).values_list("organizer_id", flat=True)
    )
    peer_ids |= set(
        DirectMessage.objects.filter(Q(sender=user) | Q(recipient=user)).values_list("sender_id", flat=True)
    )
    peer_ids |= set(
        DirectMessage.objects.filter(Q(sender=user) | Q(recipient=user)).values_list("recipient_id", flat=True)
    )
    peer_ids.discard(user.id)

    unread_by_peer: dict[str, int] = {}
    for row in DirectMessage.objects.filter(recipient=user, read_at__isnull=True).values_list("sender_id", flat=True):
        key = str(row)
        unread_by_peer[key] = unread_by_peer.get(key, 0) + 1

    peers = User.objects.filter(id__in=peer_ids).order_by("full_name", "phone")
    result = []
    for p in peers:
        last = (
            DirectMessage.objects.filter(
                Q(sender=user, recipient=p) | Q(sender=p, recipient=user)
            )
            .order_by("-created_at")
            .first()
        )
        result.append({
            "user_id": str(p.id),
            "full_name": p.full_name or p.phone,
            "role": p.role,
            "unread_count": unread_by_peer.get(str(p.id), 0),
            "last_message": last.body[:80] if last else "",
            "last_message_at": last.created_at.isoformat() if last else None,
        })
    return sorted(result, key=lambda c: (c["unread_count"] == 0, c["last_message_at"] or ""), reverse=False)


@transaction.atomic
def list_thread_and_mark_read(user: User, peer_id) -> list[DirectMessage]:
    peer = User.objects.filter(pk=peer_id).first()
    if not peer or not can_direct_message(user, peer):
        raise RuleViolation("forbidden", "You cannot message this user.")
    now = get_now()
    DirectMessage.objects.filter(sender=peer, recipient=user, read_at__isnull=True).update(read_at=now)
    return list(
        DirectMessage.objects.filter(
            Q(sender=user, recipient=peer) | Q(sender=peer, recipient=user)
        )
        .select_related("sender", "recipient")
        .order_by("created_at")[:100]
    )


@transaction.atomic
def send_direct_message(user: User, peer_id, body: str) -> DirectMessage:
    peer = User.objects.filter(pk=peer_id).first()
    if not peer or not can_direct_message(user, peer):
        raise RuleViolation("forbidden", "You cannot message this user.")
    cleaned = body.strip()
    if not cleaned:
        raise RuleViolation("invalid_message", "Message cannot be empty.")
    if len(cleaned) > 2000:
        raise RuleViolation("invalid_message", "Message exceeds 2000 character limit.")
    msg = DirectMessage.objects.create(sender=user, recipient=peer, body=cleaned)
    audit.append_event(
        "direct_message.sent",
        {"message_id": str(msg.id)},
        actor=user,
    )
    return msg


@transaction.atomic
def mark_group_messages_read(user: User, group: Group) -> None:
    now = get_now()
    GroupMessageRead.objects.update_or_create(
        group=group,
        user=user,
        defaults={"last_read_at": now},
    )


def get_unread_summary(user: User) -> dict:
    dm_unread = DirectMessage.objects.filter(recipient=user, read_at__isnull=True).count()
    by_peer: dict[str, int] = {}
    for sid in DirectMessage.objects.filter(recipient=user, read_at__isnull=True).values_list("sender_id", flat=True):
        key = str(sid)
        by_peer[key] = by_peer.get(key, 0) + 1

    group_ids = _user_group_ids(user)
    reads = {
        r.group_id: r.last_read_at
        for r in GroupMessageRead.objects.filter(user=user, group_id__in=group_ids)
    }
    by_group: dict[str, int] = {}
    group_unread = 0
    for gid in group_ids:
        qs = GroupMessage.objects.filter(group_id=gid, is_removed=False).exclude(sender=user)
        if gid in reads:
            qs = qs.filter(created_at__gt=reads[gid])
        count = qs.count()
        if count > 0:
            by_group[str(gid)] = count
            group_unread += count

    return {
        "total_unread": dm_unread + group_unread,
        "dm_unread": dm_unread,
        "group_unread": group_unread,
        "by_peer": by_peer,
        "by_group": by_group,
    }
