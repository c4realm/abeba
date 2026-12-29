"""Annual platform service commission (distinct from the Charter 2% early-recipient premium).

Production collection remains disabled unless PLATFORM_ANNUAL_COMMISSION_ENABLED=true.
"""
from collections.abc import Iterable
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.db import transaction

from apps.accounts.models import User
from apps.core.clock import get_now
from apps.money.models import AnnualCommission, LedgerEntry, Payment
from services.rules import ADDIS, CENT


def get_commission_rate() -> Decimal:
    return Decimal(str(getattr(settings, "PLATFORM_ANNUAL_COMMISSION_RATE", "0.02")))


def is_commission_collection_enabled() -> bool:
    return bool(getattr(settings, "PLATFORM_ANNUAL_COMMISSION_ENABLED", False))


def calculate_annual_platform_commission(
    eligible_contributions: Iterable[Decimal],
    rate: Decimal | None = None,
) -> tuple[Decimal, Decimal]:
    """Calculate (eligible_volume, commission_amount) using Decimal only.

    Caller must supply only unique, settled, unreversed member contribution amounts
    for the relevant 12-month period.
    """
    effective_rate = rate if rate is not None else get_commission_rate()
    if not isinstance(effective_rate, Decimal):
        raise TypeError("Commission rate must use Decimal.")
    if effective_rate < Decimal("0") or effective_rate > Decimal("0.25"):
        raise ValueError("Commission rate must be between 0 and 0.25.")

    total = Decimal("0.00")
    for amount in eligible_contributions:
        if not isinstance(amount, Decimal):
            raise TypeError("Financial amounts must use Decimal.")
        if amount < Decimal("0"):
            raise ValueError("Eligible contribution amounts cannot be negative.")
        total += amount

    commission = (total * effective_rate).quantize(CENT, rounding=ROUND_HALF_UP)
    return total.quantize(CENT, rounding=ROUND_HALF_UP), commission


def get_eligible_contributions_for_period(
    user: User,
    period_start: date,
    period_end: date,
) -> list[Decimal]:
    """Return unique settled, unreversed contribution amounts directly from verified ledger & payment records.

    Explicitly excludes:
    - failed, pending, rejected, expired, or reversed payments
    - payouts, holdbacks, releases, early-recipient premiums, bonuses, fees, covers, refunds
    - duplicate payment rows (deduped by obligation id via LedgerEntry idempotency key `contrib:<id>`)
    """
    confirmed_obligation_ids = set(
        Payment.objects.filter(
            membership__user=user,
            status=Payment.Status.CONFIRMED,
        )
        .exclude(
            normalized_state__in=(
                Payment.NormalizedState.FAILED,
                Payment.NormalizedState.EXPIRED,
                Payment.NormalizedState.REVERSED,
                Payment.NormalizedState.PENDING,
            )
        )
        .values_list("obligation_id", flat=True)
    )

    entries = LedgerEntry.objects.filter(
        membership__user=user,
        kind=LedgerEntry.Kind.CONTRIBUTION,
        amount__gt=Decimal("0.00"),
        created_at__date__gte=period_start,
        created_at__date__lte=period_end,
    ).select_related("cycle")

    seen_keys: set[str] = set()
    amounts: list[Decimal] = []
    for entry in entries:
        # Exclude contributions not backed by a confirmed, unreversed payment (e.g., internal holdback cover)
        if not entry.idempotency_key or not entry.idempotency_key.startswith("contrib:"):
            continue
        ob_id = entry.idempotency_key.split("contrib:", 1)[1]
        if ob_id not in {str(x) for x in confirmed_obligation_ids}:
            continue
        if entry.idempotency_key in seen_keys:
            continue
        seen_keys.add(entry.idempotency_key)
        amounts.append(entry.amount.quantize(CENT, rounding=ROUND_HALF_UP))
    return amounts


def default_annual_window() -> tuple[date, date]:
    today = get_now().astimezone(ADDIS).date()
    return today - timedelta(days=364), today


def estimate_member_commission(
    user: User,
    period_start: date | None = None,
    period_end: date | None = None,
) -> dict:
    start, end = (period_start, period_end) if (period_start and period_end) else default_annual_window()
    rate = get_commission_rate()
    amounts = get_eligible_contributions_for_period(user, start, end)
    volume, commission = calculate_annual_platform_commission(amounts, rate=rate)
    return {
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "eligible_contribution_count": len(amounts),
        "eligible_volume": str(volume),
        "rate": str(rate),
        "estimated_commission": str(commission),
        "collection_enabled": is_commission_collection_enabled(),
        "note": (
            "Annual platform service commission is separate from the Equb Charter "
            "2% early-recipient premium."
        ),
    }


@transaction.atomic
def snapshot_annual_commission(user: User, period_start: date, period_end: date) -> tuple[AnnualCommission, bool]:
    """Idempotently record a member's 12-month commission summary (PREVIEW when collection is disabled)."""
    existing = AnnualCommission.objects.filter(
        user=user, period_start=period_start, period_end=period_end
    ).first()
    if existing:
        return existing, False

    rate = get_commission_rate()
    amounts = get_eligible_contributions_for_period(user, period_start, period_end)
    volume, commission = calculate_annual_platform_commission(amounts, rate=rate)
    status = (
        AnnualCommission.Status.PENDING
        if is_commission_collection_enabled() and commission > Decimal("0.00")
        else AnnualCommission.Status.PREVIEW
    )
    record = AnnualCommission.objects.create(
        user=user,
        period_start=period_start,
        period_end=period_end,
        eligible_volume=volume,
        rate=rate,
        commission_amount=commission,
        status=status,
        receipt_no=f"COM-{period_end.year}-{str(user.id)[:8].upper()}",
    )
    return record, True
