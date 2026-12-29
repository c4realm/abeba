from dataclasses import dataclass
from decimal import Decimal

from django.db import transaction
from django.db.models import Q, Sum

from apps.audit.models import AuditEvent
from apps.cycles.models import Obligation
from apps.money.models import LedgerEntry, Payment, Payout, ShortfallCover

CENT = Decimal("0.01")


@dataclass(frozen=True)
class ReconciliationResult:
    group_id: str
    pot_balance: Decimal
    expected_pot: Decimal
    drift: Decimal
    confirmed_payments: Decimal
    guarantor_covers: Decimal
    uncollected_guarantor_cover: Decimal
    payouts_net: Decimal
    holdback_releases: Decimal
    late_bonuses: Decimal


def _audit_amount_total(group, action: str) -> Decimal:
    total = Decimal("0.00")
    for event in AuditEvent.objects.filter(group_id=group.id, action=action).only("id", "payload"):
        if "amount" not in event.payload:
            raise ValueError(f"AuditEvent {event.id} ({action}) is missing required 'amount' field")
        total += Decimal(str(event.payload["amount"]))
    return total.quantize(CENT)


@transaction.atomic
def record(group, kind, amount, membership=None, cycle=None, key=None):
    """Insert a ledger row. Returns (entry, created). Same key twice returns the original (idempotent)."""
    if key:
        existing = LedgerEntry.objects.filter(idempotency_key=key).first()
        if existing:
            return existing, False
    entry = LedgerEntry.objects.create(group=group, kind=kind, amount=amount, membership=membership,
                                       cycle=cycle, idempotency_key=key)
    return entry, True


def balance(group, kind=None, membership=None) -> Decimal:
    qs = LedgerEntry.objects.filter(group=group)
    if kind:
        if isinstance(kind, (list, tuple, set)):
            qs = qs.filter(kind__in=kind)
        else:
            qs = qs.filter(kind=kind)
    if membership is not None:
        qs = qs.filter(membership=membership)
    total = qs.aggregate(t=Sum("amount"))["t"] or Decimal("0")
    return Decimal(total).quantize(CENT)


def member_holdback_balance(group, membership) -> Decimal:
    """Remaining holdback held by the pot for this member.

    Sign convention:
    - HOLDBACK (+): withheld from the member's payout.
    - RELEASE (-): returned to the member after an on-time contribution.
    - COVER (-): holdback applied to cover the member's own defaulted obligation.
    - COVER (+): cash cover from a guarantor (excluded here; it is not member holdback).
    """
    qs = LedgerEntry.objects.filter(group=group, membership=membership).filter(
        Q(kind__in=(LedgerEntry.Kind.HOLDBACK, LedgerEntry.Kind.RELEASE))
        | Q(kind=LedgerEntry.Kind.COVER, amount__lt=Decimal("0.00"))
    )
    total = qs.aggregate(t=Sum("amount"))["t"] or Decimal("0")
    return max(Decimal("0.00"), Decimal(total).quantize(CENT))


def premium_pool_balance(group) -> Decimal:
    """Remaining early-premium pool available for late-tier bonuses (+premium - bonus)."""
    bal = balance(group, kind=(LedgerEntry.Kind.PREMIUM, LedgerEntry.Kind.BONUS))
    return max(Decimal("0.00"), bal)


def reconcile(group) -> ReconciliationResult:
    """Reconcile the group's ledger pot balance against non-ledger source records.

    Ledger terms grouped by cash flow:
    - +CONTRIBUTION (payment) + +FEE (payment) == SUM(Payment.amount for CONFIRMED)
    - +CONTRIBUTION (holdback cover) + -COVER (holdback cover) == 0.00 (internal reclassification)
    - +COVER (guarantor cover) == SUM(ShortfallCover.amount for source=GUARANTOR)
    - -PAYOUT(gross) + HOLDBACK + PREMIUM + SETOFF == -SUM(Payout.net)
    - -RELEASE == -SUM(AuditEvent.payload['amount'] for action='holdback.released')
    - -BONUS == -SUM(AuditEvent.payload['amount'] for action='bonus.distributed')

    Payout.net already equals gross - premium - holdback - setoff, so premium, holdback, and
    setoff are not added separately (that would double-count them). There are no dedicated
    HoldbackRelease or BonusDistribution tables yet, so those two outflows are read from the
    append-only, hash-chained AuditEvent log.

    Limitation: guarantor cover is currently booked as cash in the pot immediately with no
    separate guarantor payment collection flow, so drift == 0.00 is blind to uncollected
    guarantor cover. Inspect `uncollected_guarantor_cover` alongside `drift`.
    """
    pot_balance = balance(group)
    confirmed_payments = Decimal(
        Payment.objects.filter(group=group, status=Payment.Status.CONFIRMED).aggregate(t=Sum("amount"))["t"]
        or Decimal("0")
    ).quantize(CENT)
    guarantor_covers = Decimal(
        ShortfallCover.objects.filter(
            group=group, source=ShortfallCover.Source.GUARANTOR
        ).aggregate(t=Sum("amount"))["t"]
        or Decimal("0")
    ).quantize(CENT)
    payouts_net = Decimal(
        Payout.objects.filter(cycle__group=group).aggregate(t=Sum("net"))["t"] or Decimal("0")
    ).quantize(CENT)
    holdback_releases = _audit_amount_total(group, "holdback.released")
    late_bonuses = _audit_amount_total(group, "bonus.distributed")

    expected_pot = (
        confirmed_payments + guarantor_covers - payouts_net - holdback_releases - late_bonuses
    ).quantize(CENT)
    drift = (pot_balance - expected_pot).quantize(CENT)
    return ReconciliationResult(
        group_id=str(group.id),
        pot_balance=pot_balance,
        expected_pot=expected_pot,
        drift=drift,
        confirmed_payments=confirmed_payments,
        guarantor_covers=guarantor_covers,
        uncollected_guarantor_cover=guarantor_covers,
        payouts_net=payouts_net,
        holdback_releases=holdback_releases,
        late_bonuses=late_bonuses,
    )


def group_ledger_summary(group, membership=None) -> dict:
    fees_outstanding = Decimal(
        Obligation.objects.filter(
            cycle__group=group,
            status__in=(Obligation.Status.CURE, Obligation.Status.DEFAULTED),
            paid_at__isnull=True,
        ).aggregate(t=Sum("fee_applied"))["t"]
        or Decimal("0")
    ).quantize(CENT)
    summary = {
        "pot_balance": str(balance(group)),
        "contributions": str(balance(group, kind=LedgerEntry.Kind.CONTRIBUTION)),
        "fees": str(balance(group, kind=LedgerEntry.Kind.FEE)),
        "fees_outstanding": str(fees_outstanding),
        "premium_pool": str(premium_pool_balance(group)),
    }
    if membership is not None:
        summary["member"] = {
            "contributed": str(balance(group, kind=LedgerEntry.Kind.CONTRIBUTION, membership=membership)),
            "fees": str(balance(group, kind=LedgerEntry.Kind.FEE, membership=membership)),
            "holdback_held": str(member_holdback_balance(group, membership)),
        }
    return summary
