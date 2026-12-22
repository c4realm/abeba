from datetime import datetime
from decimal import Decimal

from apps.cycles.models import Obligation
from apps.money.models import LedgerEntry
from services import ledger
from services.deadlines import process_deadlines
from services.ladder import ADDIS


def test_unpaid_fee_does_not_inflate_pot(setup_obligation):
    """Step 0: entering cure charges fee_applied but must NOT book cash in the ledger."""
    group, _, ob = setup_obligation()

    process_deadlines(now=datetime(2026, 11, 13, 9, tzinfo=ADDIS))

    ob.refresh_from_db()
    assert ob.status == Obligation.Status.CURE
    assert ob.fee_applied == Decimal("50.00")
    assert ledger.balance(group) == Decimal("0.00")
    assert not LedgerEntry.objects.filter(group=group, kind=LedgerEntry.Kind.FEE).exists()
