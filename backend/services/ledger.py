from decimal import Decimal

from django.db import transaction
from django.db.models import Sum

from apps.money.models import LedgerEntry

CENT = Decimal("0.01")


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
    """Remaining holdback held by the pot for this member (+holdback - release - cover)."""
    bal = balance(group, kind=(LedgerEntry.Kind.HOLDBACK, LedgerEntry.Kind.RELEASE, LedgerEntry.Kind.COVER),
                  membership=membership)
    return max(Decimal("0.00"), bal)


def premium_pool_balance(group) -> Decimal:
    """Remaining early-premium pool available for late-tier bonuses (+premium - bonus)."""
    bal = balance(group, kind=(LedgerEntry.Kind.PREMIUM, LedgerEntry.Kind.BONUS))
    return max(Decimal("0.00"), bal)


def group_ledger_summary(group, membership=None) -> dict:
    summary = {
        "pot_balance": str(balance(group)),
        "contributions": str(balance(group, kind=LedgerEntry.Kind.CONTRIBUTION)),
        "fees": str(balance(group, kind=LedgerEntry.Kind.FEE)),
        "premium_pool": str(premium_pool_balance(group)),
    }
    if membership is not None:
        summary["member"] = {
            "contributed": str(balance(group, kind=LedgerEntry.Kind.CONTRIBUTION, membership=membership)),
            "fees": str(balance(group, kind=LedgerEntry.Kind.FEE, membership=membership)),
            "holdback_held": str(member_holdback_balance(group, membership)),
        }
    return summary
