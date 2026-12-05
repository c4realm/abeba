"""Guarantor nomination and acceptance (Charter 6.4 / 6.6)."""
from decimal import Decimal

from django.db import transaction

from apps.accounts.models import User
from apps.core.clock import get_now
from apps.groups.models import Group, Guarantor, Membership
from services import accounts as account_service
from services import audit
from services.groups import RuleViolation
from services.payout import q
from services.rules import D


@transaction.atomic
def nominate_guarantor(group: Group, user: User, guarantor_phone: str) -> Guarantor:
    membership = Membership.objects.select_for_update().filter(
        group=group, user=user, status__in=(Membership.Status.APPROVED, Membership.Status.ACTIVE)
    ).first()
    if not membership:
        raise RuleViolation("not_found", "Membership not found.")
    if group.status not in (Group.Status.RECRUITING, Group.Status.LOCKED, Group.Status.ACTIVE):
        raise RuleViolation("state", "Cannot nominate a guarantor in this group state.")

    guarantor_user = User.objects.filter(phone=guarantor_phone).first()
    if not guarantor_user:
        raise RuleViolation("not_found", "Guarantor user not found.")
    if guarantor_user.id == user.id:
        raise RuleViolation("forbidden", "You cannot guarantee yourself.")
    if guarantor_user.standing != User.Standing.GOOD:
        raise RuleViolation("eligibility", "Guarantor must have good standing.")
    if guarantor_user.email_verified_at is None or not account_service.is_adult(guarantor_user.birth_date):
        raise RuleViolation("eligibility", "Guarantor must be 18+ with a verified email.")

    existing = Guarantor.objects.filter(
        guaranteed_membership=membership, guarantor_user=guarantor_user
    ).first()
    if existing and existing.status in (Guarantor.Status.PENDING, Guarantor.Status.ACCEPTED):
        raise RuleViolation("duplicate", "This guarantor is already nominated or accepted.")

    max_liability = q(D(group.contribution) * group.member_count)
    if existing:
        existing.status = Guarantor.Status.PENDING
        existing.max_liability = max_liability
        existing.accepted_at = None
        existing.save()
        guarantor = existing
    else:
        guarantor = Guarantor.objects.create(
            group=group,
            guaranteed_membership=membership,
            guarantor_user=guarantor_user,
            max_liability=max_liability,
        )
    audit.append_event(
        "guarantor.nominated",
        {"guarantor": str(guarantor.id), "membership": str(membership.id)},
        actor=user,
        group=group,
    )
    return guarantor


@transaction.atomic
def respond_guarantor(guarantor_id, actor: User, accept: bool) -> Guarantor:
    guarantor = Guarantor.objects.select_for_update().select_related("group", "guarantor_user").filter(
        pk=guarantor_id, guarantor_user=actor
    ).first()
    if not guarantor:
        raise RuleViolation("not_found", "Guarantor request not found.")
    if guarantor.status != Guarantor.Status.PENDING:
        raise RuleViolation("state", "Guarantor request has already been responded to.")
    if actor.standing != User.Standing.GOOD:
        raise RuleViolation("restricted", "Your account standing does not allow guaranteeing.")

    guarantor.status = Guarantor.Status.ACCEPTED if accept else Guarantor.Status.REJECTED
    guarantor.accepted_at = get_now() if accept else None
    guarantor.save(update_fields=["status", "accepted_at"])
    audit.append_event(
        "guarantor.accepted" if accept else "guarantor.rejected",
        {"guarantor": str(guarantor.id), "membership": str(guarantor.guaranteed_membership_id)},
        actor=actor,
        group=guarantor.group,
    )
    return guarantor


def remaining_guarantor_liability(guarantor: Guarantor) -> Decimal:
    from django.db.models import Sum

    from apps.money.models import ShortfallCover

    used = ShortfallCover.objects.filter(guarantor=guarantor).aggregate(t=Sum("amount"))["t"] or Decimal("0")
    return max(Decimal("0.00"), q(guarantor.max_liability - D(used)))
