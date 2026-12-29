"""Contribution payments (sandbox + cash acknowledgement) and holdback release logic."""
import secrets
from datetime import timedelta
from decimal import Decimal

from django.db import transaction

from apps.accounts.models import User
from apps.core.clock import get_now
from apps.cycles.models import Notice, Obligation
from apps.groups.models import Group, Membership
from apps.money.models import LedgerEntry, Payment, ShortfallCover
from services import accounts as account_service
from services import audit, cycles, ledger, tiers
from services.groups import RuleViolation
from services.payout import q
from services.rules import D, get_rules

PAYABLE_STATUSES = (
    Obligation.Status.SCHEDULED,
    Obligation.Status.DUE,
    Obligation.Status.LATE,
    Obligation.Status.CURE,
    Obligation.Status.DEFAULTED,
)
ON_TIME_STATUSES = (Obligation.Status.SCHEDULED, Obligation.Status.DUE, Obligation.Status.LATE)


def _is_obligation_payable(obligation: Obligation) -> bool:
    if obligation.status in PAYABLE_STATUSES:
        return True
    return (
        obligation.status == Obligation.Status.COVERED
        and ShortfallCover.objects.filter(
            obligation=obligation, source=ShortfallCover.Source.PAYOUT_CLAIM, settled_at__isnull=True
        ).exists()
    )


def _confirm_obligation_payment(obligation: Obligation, payment: Payment, now) -> None:
    group = obligation.cycle.group
    membership = obligation.membership
    was_on_time = obligation.status in ON_TIME_STATUSES

    ledger.record(
        group,
        LedgerEntry.Kind.CONTRIBUTION,
        obligation.amount,
        membership=membership,
        cycle=obligation.cycle,
        key=f"contrib:{obligation.id}",
    )
    # Book only the fee actually collected in this confirmed payment, never at charge time.
    fee_collected = max(Decimal("0.00"), q(payment.amount - obligation.amount))
    if fee_collected > Decimal("0.00"):
        ledger.record(
            group,
            LedgerEntry.Kind.FEE,
            fee_collected,
            membership=membership,
            cycle=obligation.cycle,
            key=f"fee:{obligation.id}",
        )
    ShortfallCover.objects.filter(
        obligation=obligation, source=ShortfallCover.Source.PAYOUT_CLAIM, settled_at__isnull=True
    ).update(settled_at=now)
    obligation.status = Obligation.Status.PAID
    obligation.paid_at = now
    obligation.save(update_fields=["status", "paid_at"])

    if was_on_time:
        held = ledger.member_holdback_balance(group, membership)
        if held > Decimal("0.00"):
            rules = get_rules(group)
            tier = membership.tier or tiers.tier_for_slot(membership.slot, group.member_count)
            rate = D(rules["holdback_rates"][tier])
            release_amt = min(held, q(D(group.contribution) * rate))
            if release_amt > Decimal("0.00"):
                ledger.record(
                    group,
                    LedgerEntry.Kind.RELEASE,
                    -release_amt,
                    membership=membership,
                    cycle=obligation.cycle,
                    key=f"release:{obligation.id}",
                )
                audit.append_event(
                    "holdback.released",
                    {"membership": str(membership.id), "cycle": str(obligation.cycle_id), "amount": str(release_amt)},
                    actor=membership.user,
                    group=group,
                )

    user = User.objects.select_for_update().get(pk=membership.user_id)
    account_service.restore_standing_if_clear(user, group=group)

    audit.append_event(
        "payment.confirmed",
        {
            "payment": str(payment.id),
            "obligation": str(obligation.id),
            "method": payment.method,
            "amount": str(payment.amount),
            "fee_collected": str(fee_collected),
        },
        actor=payment.confirmed_by or membership.user,
        group=group,
    )


@transaction.atomic
def pay_obligation(
    user: User,
    obligation_id,
    method: str,
    idempotency_key: str,
    simulate_failure: bool = False,
) -> tuple[Payment, bool]:
    if not idempotency_key:
        raise RuleViolation("idempotency_required", "Idempotency key is required.")

    existing = Payment.objects.select_related("membership").filter(idempotency_key=idempotency_key).first()
    if existing:
        if existing.membership.user_id != user.id or str(existing.obligation_id) != str(obligation_id):
            raise RuleViolation("idempotency_conflict", "Idempotency key already used for another payment.")
        return existing, False

    obligation = (
        Obligation.objects.select_for_update()
        .select_related("cycle__group", "membership__user")
        .filter(pk=obligation_id, membership__user=user)
        .first()
    )
    if not obligation:
        raise RuleViolation("not_found", "Obligation not found.")

    group = obligation.cycle.group
    if group.status != Group.Status.ACTIVE:
        raise RuleViolation("state", "Payments are only accepted for active groups.")

    if not _is_obligation_payable(obligation):
        raise RuleViolation("state", "This obligation is already settled.")

    now = get_now()
    total_due = q(obligation.amount + obligation.fee_applied)
    ref = f"{method[:3].upper()}-{secrets.token_hex(4).upper()}"

    if method == Payment.Method.SANDBOX:
        if simulate_failure:
            payment = Payment.objects.create(
                group=group,
                obligation=obligation,
                membership=obligation.membership,
                method=method,
                amount=total_due,
                status=Payment.Status.FAILED,
                idempotency_key=idempotency_key,
                reference=ref,
            )
            audit.append_event(
                "payment.failed",
                {"payment": str(payment.id), "obligation": str(obligation.id)},
                actor=user,
                group=group,
            )
            return payment, True

        payment = Payment.objects.create(
            group=group,
            obligation=obligation,
            membership=obligation.membership,
            method=method,
            amount=total_due,
            status=Payment.Status.CONFIRMED,
            idempotency_key=idempotency_key,
            reference=ref,
            confirmed_by=user,
            confirmed_at=now,
        )
        _confirm_obligation_payment(obligation, payment, now)
        return payment, True

    if method == Payment.Method.CASH:
        if Payment.objects.filter(obligation=obligation, status=Payment.Status.PENDING_ACK).exists():
            raise RuleViolation("pending_exists", "A cash payment is already awaiting acknowledgement.")
        payment = Payment.objects.create(
            group=group,
            obligation=obligation,
            membership=obligation.membership,
            method=method,
            amount=total_due,
            status=Payment.Status.PENDING_ACK,
            idempotency_key=idempotency_key,
            reference=ref,
            ack_deadline_at=now + timedelta(hours=48),
        )
        audit.append_event(
            "payment.cash_submitted",
            {"payment": str(payment.id), "obligation": str(obligation.id), "amount": str(total_due)},
            actor=user,
            group=group,
        )
        return payment, True

    raise RuleViolation("invalid_method", "Unsupported payment method.")


@transaction.atomic
def acknowledge_cash_payment(actor: User, payment_id, approve: bool = True) -> Payment:
    payment = (
        Payment.objects.select_for_update()
        .select_related("group", "obligation__cycle__group", "membership__user")
        .filter(pk=payment_id)
        .first()
    )
    if not payment:
        raise RuleViolation("not_found", "Payment not found.")

    group = payment.group
    is_member = Membership.objects.filter(
        group=group, user=actor, status=Membership.Status.ACTIVE
    ).exists()
    if not is_member:
        raise RuleViolation("not_found", "Payment not found.")

    if payment.membership.user_id == actor.id:
        raise RuleViolation("forbidden", "You cannot acknowledge your own cash payment.")
    if payment.membership.user_id != group.organizer_id and group.organizer_id != actor.id:
        raise RuleViolation("forbidden", "Only the group organizer can acknowledge member cash payments.")

    if payment.status != Payment.Status.PENDING_ACK:
        raise RuleViolation("state", "Payment is not awaiting acknowledgement.")
    if not _is_obligation_payable(payment.obligation):
        raise RuleViolation("state", "Obligation is already settled.")

    now = get_now()
    if approve and payment.ack_deadline_at and now > payment.ack_deadline_at:
        raise RuleViolation("expired", "Cash acknowledgement window (48h) has expired.")
    payment.confirmed_by = actor
    payment.confirmed_at = now
    if approve:
        payment.status = Payment.Status.CONFIRMED
        payment.save(update_fields=["status", "confirmed_by", "confirmed_at"])
        _confirm_obligation_payment(payment.obligation, payment, now)
    else:
        payment.status = Payment.Status.REJECTED
        payment.save(update_fields=["status", "confirmed_by", "confirmed_at"])
        audit.append_event(
            "payment.cash_rejected",
            {"payment": str(payment.id), "obligation": str(payment.obligation_id)},
            actor=actor,
            group=group,
        )
    return payment


@transaction.atomic
def expire_stale_cash_payments(now=None) -> int:
    """Reject cash payments whose 48h acknowledgement deadline has elapsed."""
    now = now or get_now()
    qs = (
        Payment.objects.select_for_update()
        .select_related("group", "obligation__cycle", "membership__user")
        .filter(
            method=Payment.Method.CASH,
            status=Payment.Status.PENDING_ACK,
            ack_deadline_at__lte=now,
        )
    )
    count = 0
    for p in qs:
        p.status = Payment.Status.REJECTED
        p.confirmed_at = now
        p.save(update_fields=["status", "confirmed_at"])
        audit.append_event(
            "payment.cash_expired",
            {"payment": str(p.id), "obligation": str(p.obligation_id)},
            group=p.group,
        )
        cycles.emit_notice(
            p.membership.user,
            p.group,
            p.obligation,
            Notice.Kind.CASH_EXPIRED,
            f"Cash payment expired: {p.group.name} cycle {p.obligation.cycle.number}",
            "Your cash payment was not acknowledged within 48 hours and has been marked rejected. Please resubmit.",
            f"cash_exp:{p.id}",
            send_email=True,
        )
        count += 1
    return count
