from datetime import date, datetime, timedelta
from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from apps.accounts.models import User
from apps.cycles.models import Cycle, Obligation
from apps.groups.models import Group, Membership
from apps.money.models import LedgerEntry, Payment, ShortfallCover
from services import groups as group_service
from services import guarantors as guarantor_service
from services import ledger, payments, payout
from services.deadlines import process_deadlines
from services.ladder import ADDIS


def _user(phone: str, name: str = "User") -> User:
    return User.objects.create_user(
        phone,
        "Str0ng-pass-1234",
        full_name=name,
        email=f"{phone[-6:]}@example.com",
        email_verified_at=timezone.now(),
        birth_date=date(2000, 1, 1),
    )


def _setup_active_group(n=3, contribution="1000.00", first_due=date(2026, 11, 10), prefix="40"):
    users = [_user(f"+251911{prefix}000{i}", f"U{i}") for i in range(1, n + 1)]
    org = users[0]
    group = group_service.create_group(org, f"Integrity {prefix}", n, contribution, "monthly")
    group_service.open_recruiting(group, org)
    org_m = Membership.objects.get(group=group, user=org)
    group_service.approve_member(group, org, org_m.id, slot=1)
    for idx, u in enumerate(users[1:], start=2):
        m = group_service.join_group(u, group.invite_code)
        group_service.approve_member(group, org, m.id, slot=idx)
    digest = group.terms.order_by("-version").first().terms_hash
    for u in users:
        group_service.accept_terms(group, u, digest)
    group_service.lock_group(group, org)
    group_service.start_group(group, org, first_due_date=date(2027, 1, 10))
    for i, c in enumerate(Cycle.objects.filter(group=group).order_by("number")):
        c.due_date = first_due + timedelta(days=30 * i)
        c.save(update_fields=["due_date"])
    return group, users


def _pay_cycle_on_time(cycle: Cycle, users, key_prefix: str):
    for u in users:
        ob = Obligation.objects.get(cycle=cycle, membership__user=u)
        payments.pay_obligation(u, ob.id, Payment.Method.SANDBOX, f"{key_prefix}-c{cycle.number}-{u.id}")


def test_unpaid_fee_does_not_inflate_pot(setup_obligation):
    """Step 0: entering cure charges fee_applied but must NOT book cash in the ledger."""
    group, _, ob = setup_obligation()

    process_deadlines(now=datetime(2026, 11, 13, 9, tzinfo=ADDIS))

    ob.refresh_from_db()
    assert ob.status == Obligation.Status.CURE
    assert ob.fee_applied == Decimal("50.00")
    assert ledger.balance(group) == Decimal("0.00")
    assert not LedgerEntry.objects.filter(group=group, kind=LedgerEntry.Kind.FEE).exists()
    summary = ledger.group_ledger_summary(group)
    assert summary["fees"] == "0.00"
    assert summary["fees_outstanding"] == "50.00"
    assert ledger.reconcile(group).drift == Decimal("0.00")


def test_paying_total_due_books_contrib_and_fee_idempotent(setup_obligation):
    group, m, ob = setup_obligation()
    process_deadlines(now=datetime(2026, 11, 13, 9, tzinfo=ADDIS))
    ob.refresh_from_db()
    assert ob.fee_applied == Decimal("50.00")

    p1, created1 = payments.pay_obligation(m.user, ob.id, Payment.Method.SANDBOX, "pay-fee-1")
    p2, created2 = payments.pay_obligation(m.user, ob.id, Payment.Method.SANDBOX, "pay-fee-1")
    assert created1 is True and created2 is False
    assert p1.id == p2.id
    assert p1.amount == Decimal("1050.00")

    # Simulate a second confirmation call directly: ledger idempotency keys prevent double booking.
    ob.refresh_from_db()
    payments._confirm_obligation_payment(ob, p1, timezone.now())

    contrib_rows = LedgerEntry.objects.filter(group=group, kind=LedgerEntry.Kind.CONTRIBUTION)
    fee_rows = LedgerEntry.objects.filter(group=group, kind=LedgerEntry.Kind.FEE)
    assert contrib_rows.count() == 1 and contrib_rows.first().amount == Decimal("1000.00")
    assert fee_rows.count() == 1 and fee_rows.first().amount == Decimal("50.00")
    assert ledger.balance(group) == Decimal("1050.00")

    summary = ledger.group_ledger_summary(group, membership=m)
    assert summary["fees"] == "50.00"
    assert summary["fees_outstanding"] == "0.00"
    assert summary["member"]["fees"] == "50.00"
    assert ledger.reconcile(group).drift == Decimal("0.00")


def test_cash_submitted_before_fee_acknowledged_after_books_zero_fee(db):
    """No fee waiver is invented: fee_applied remains 50.00, while fee_collected is 0.00."""
    group, (u1, u2, u3) = _setup_active_group(prefix="41")
    c1 = Cycle.objects.get(group=group, number=1)
    _pay_cycle_on_time(c1, (u1, u3), "cbf")
    ob = Obligation.objects.get(cycle=c1, membership__user=u2)

    payment, created = payments.pay_obligation(u2, ob.id, Payment.Method.CASH, "cash-before-fee-1")
    assert created is True
    assert payment.amount == Decimal("1000.00")

    # Deadline passes into cure before organizer acknowledges the cash payment.
    process_deadlines(now=datetime.combine(c1.due_date, datetime.min.time(), tzinfo=ADDIS) + timedelta(days=3, hours=9))
    ob.refresh_from_db()
    assert ob.status == Obligation.Status.CURE
    assert ob.fee_applied == Decimal("50.00")
    assert LedgerEntry.objects.filter(group=group, kind=LedgerEntry.Kind.FEE).count() == 0

    payments.acknowledge_cash_payment(u1, payment.id, approve=True)
    ob.refresh_from_db()
    assert ob.status == Obligation.Status.PAID
    assert ob.fee_applied == Decimal("50.00")  # unchanged: waiver policy requires human decision
    assert LedgerEntry.objects.filter(group=group, kind=LedgerEntry.Kind.FEE).count() == 0
    assert ledger.balance(group) == Decimal("3000.00")
    summary = ledger.group_ledger_summary(group)
    assert summary["fees"] == "0.00"
    assert summary["fees_outstanding"] == "0.00"
    assert ledger.reconcile(group).drift == Decimal("0.00")


def test_payout_claim_setoff_has_no_phantom_fee_and_zero_drift(db):
    group, (u1, u2, u3) = _setup_active_group(prefix="42")
    c1 = Cycle.objects.get(group=group, number=1)
    _pay_cycle_on_time(c1, (u1, u2), "pc")
    ob3_c1 = Obligation.objects.get(cycle=c1, membership__user=u3)

    # u3 defaults in cycle 1 via process_deadlines (fee_applied = 50.00, no ledger fee row).
    process_deadlines(now=datetime.combine(c1.due_date, datetime.min.time(), tzinfo=ADDIS) + timedelta(days=7))
    ob3_c1.refresh_from_db()
    assert ob3_c1.status == Obligation.Status.DEFAULTED
    assert ob3_c1.fee_applied == Decimal("50.00")
    assert LedgerEntry.objects.filter(group=group, kind=LedgerEntry.Kind.FEE).count() == 0

    # close_cycle covers u3 via payout_claim (principal only) and still books no fee.
    payout.close_cycle(c1.id, actor=u1)
    assert ShortfallCover.objects.filter(obligation=ob3_c1, source=ShortfallCover.Source.PAYOUT_CLAIM).exists()
    assert LedgerEntry.objects.filter(group=group, kind=LedgerEntry.Kind.FEE).count() == 0
    assert ledger.reconcile(group).drift == Decimal("0.00")

    c2 = Cycle.objects.get(group=group, number=2)
    _pay_cycle_on_time(c2, (u1, u2, u3), "pc")
    payout.close_cycle(c2.id, actor=u1)
    assert ledger.reconcile(group).drift == Decimal("0.00")

    c3 = Cycle.objects.get(group=group, number=3)
    _pay_cycle_on_time(c3, (u1, u2, u3), "pc")
    p3 = payout.close_cycle(c3.id, actor=u1)
    assert p3.setoff == Decimal("1000.00")
    assert p3.net == Decimal("2000.00")
    group.refresh_from_db()
    assert group.status == Group.Status.COMPLETED
    assert LedgerEntry.objects.filter(group=group, kind=LedgerEntry.Kind.FEE).count() == 0
    res = ledger.reconcile(group)
    assert res.drift == Decimal("0.00")
    # 60.00 remaining is the undistributed early premium pool (u3 is ineligible for late bonus).
    assert res.pot_balance == Decimal("60.00")
    assert ledger.premium_pool_balance(group) == Decimal("60.00")


def test_lifecycle_all_on_time_reconciles(db):
    group, (u1, u2, u3) = _setup_active_group(prefix="43")
    for n in (1, 2, 3):
        c = Cycle.objects.get(group=group, number=n)
        _pay_cycle_on_time(c, (u1, u2, u3), "ot")
        payout.close_cycle(c.id, actor=u1)
        assert ledger.reconcile(group).drift == Decimal("0.00")

    group.refresh_from_db()
    assert group.status == Group.Status.COMPLETED
    fees_collected = ledger.balance(group, kind=LedgerEntry.Kind.FEE)
    assert fees_collected == Decimal("0.00")
    assert ledger.balance(group) == fees_collected
    assert ledger.reconcile(group).drift == Decimal("0.00")


def test_lifecycle_one_late_with_fee_reconciles_and_shows_stranded_fees(db):
    group, (u1, u2, u3) = _setup_active_group(prefix="44")
    c1 = Cycle.objects.get(group=group, number=1)
    _pay_cycle_on_time(c1, (u1, u2, u3), "lf")
    payout.close_cycle(c1.id, actor=u1)

    c2 = Cycle.objects.get(group=group, number=2)
    _pay_cycle_on_time(c2, (u1, u3), "lf")
    ob2_c2 = Obligation.objects.get(cycle=c2, membership__user=u2)
    process_deadlines(now=datetime.combine(c2.due_date, datetime.min.time(), tzinfo=ADDIS) + timedelta(days=3, hours=9))
    ob2_c2.refresh_from_db()
    assert ob2_c2.status == Obligation.Status.CURE
    assert ob2_c2.fee_applied == Decimal("50.00")
    assert ledger.balance(group, kind=LedgerEntry.Kind.FEE) == Decimal("0.00")

    p_late, _ = payments.pay_obligation(u2, ob2_c2.id, Payment.Method.SANDBOX, "lf-late-pay")
    assert p_late.amount == Decimal("1050.00")
    payout.close_cycle(c2.id, actor=u1)
    assert ledger.reconcile(group).drift == Decimal("0.00")

    c3 = Cycle.objects.get(group=group, number=3)
    _pay_cycle_on_time(c3, (u1, u2, u3), "lf")
    payout.close_cycle(c3.id, actor=u1)

    group.refresh_from_db()
    assert group.status == Group.Status.COMPLETED
    fees_collected = ledger.balance(group, kind=LedgerEntry.Kind.FEE)
    assert fees_collected == Decimal("50.00")
    # Collected fees remain in the pot until a human-approved distribution rule is implemented.
    assert ledger.balance(group) == fees_collected
    assert ledger.reconcile(group).drift == Decimal("0.00")


def test_lifecycle_holdback_cover_reconciles_with_no_phantom_fee(db):
    group, (u1, u2, u3) = _setup_active_group(prefix="45")
    c1 = Cycle.objects.get(group=group, number=1)
    _pay_cycle_on_time(c1, (u1, u2, u3), "hb")
    payout.close_cycle(c1.id, actor=u1)

    # Cycle 2: u1 (early, 600.00 holdback) defaults -> holdback covers 600, payout_claim covers 400.
    c2 = Cycle.objects.get(group=group, number=2)
    _pay_cycle_on_time(c2, (u2, u3), "hb")
    ob1_c2 = Obligation.objects.get(cycle=c2, membership__user=u1)
    process_deadlines(now=datetime.combine(c2.due_date, datetime.min.time(), tzinfo=ADDIS) + timedelta(days=7))
    ob1_c2.refresh_from_db()
    assert ob1_c2.status == Obligation.Status.DEFAULTED
    assert ob1_c2.fee_applied == Decimal("50.00")
    assert ShortfallCover.objects.filter(obligation=ob1_c2, source=ShortfallCover.Source.HOLDBACK,
                                         amount=Decimal("600.00")).exists()
    assert LedgerEntry.objects.filter(group=group, kind=LedgerEntry.Kind.FEE).count() == 0
    assert ledger.reconcile(group).drift == Decimal("0.00")

    # Partial holdback cover (N=3, u1 holdback 600 < 1000) stays defaulted with zero phantom fee.
    ob1_c2_after_hb = Obligation.objects.get(pk=ob1_c2.pk)
    assert ob1_c2_after_hb.status == Obligation.Status.DEFAULTED
    assert ledger.reconcile(group).drift == Decimal("0.00")

    # Full pure-holdback cover scenario (N=5, slot 1 early: holdback = 30% * 1000 * 4 = 1200 >= 1000).
    g5, users5 = _setup_active_group(n=5, prefix="46")
    c5_1 = Cycle.objects.get(group=g5, number=1)
    _pay_cycle_on_time(c5_1, users5, "hb5")
    p5_1 = payout.close_cycle(c5_1.id, actor=users5[0])
    assert p5_1.holdback == Decimal("1200.00")
    assert ledger.reconcile(g5).drift == Decimal("0.00")

    c5_2 = Cycle.objects.get(group=g5, number=2)
    _pay_cycle_on_time(c5_2, users5[1:], "hb5")
    ob_u1_c5_2 = Obligation.objects.get(cycle=c5_2, membership__user=users5[0])
    process_deadlines(now=datetime.combine(c5_2.due_date, datetime.min.time(), tzinfo=ADDIS) + timedelta(days=7))
    ob_u1_c5_2.refresh_from_db()
    assert ob_u1_c5_2.status == Obligation.Status.COVERED
    assert ob_u1_c5_2.fee_applied == Decimal("50.00")
    assert ShortfallCover.objects.filter(
        obligation=ob_u1_c5_2, source=ShortfallCover.Source.HOLDBACK, amount=Decimal("1000.00")
    ).exists()
    assert LedgerEntry.objects.filter(group=g5, kind=LedgerEntry.Kind.FEE).count() == 0
    payout.close_cycle(c5_2.id, actor=users5[0])
    assert ledger.reconcile(g5).drift == Decimal("0.00")

    for num in (3, 4, 5):
        cy = Cycle.objects.get(group=g5, number=num)
        _pay_cycle_on_time(cy, users5, "hb5")
        payout.close_cycle(cy.id, actor=users5[0])
        assert ledger.reconcile(g5).drift == Decimal("0.00")

    # Normal holdback member: u1's 1200 holdback covered 1000 in c2 and released 200 (capped) in c3.
    m1_5 = Membership.objects.get(group=g5, user=users5[0])
    assert ledger.member_holdback_balance(g5, m1_5) == Decimal("0.00")
    assert LedgerEntry.objects.filter(
        group=g5, membership=m1_5, kind=LedgerEntry.Kind.RELEASE, amount=Decimal("-200.00")
    ).count() == 1

    g5.refresh_from_db()
    assert g5.status == Group.Status.COMPLETED
    assert ledger.balance(g5, kind=LedgerEntry.Kind.FEE) == Decimal("0.00")
    assert ledger.balance(g5) == Decimal("0.00")
    assert ledger.reconcile(g5).drift == Decimal("0.00")


def test_lifecycle_guarantor_cover_reconciles_with_no_phantom_fee(db):
    group, (u1, u2, u3) = _setup_active_group(prefix="47")
    guar_user = _user("+251911470099", "Guarantor")
    group.refresh_from_db()
    g_obj = guarantor_service.nominate_guarantor(group, u1, guar_user.phone)
    guarantor_service.respond_guarantor(g_obj.id, guar_user, accept=True)

    c1 = Cycle.objects.get(group=group, number=1)
    _pay_cycle_on_time(c1, (u1, u2, u3), "gc")
    p1 = payout.close_cycle(c1.id, actor=u1)
    assert p1.holdback == Decimal("0.00")
    assert ledger.reconcile(group).drift == Decimal("0.00")

    c2 = Cycle.objects.get(group=group, number=2)
    _pay_cycle_on_time(c2, (u2, u3), "gc")
    ob1_c2 = Obligation.objects.get(cycle=c2, membership__user=u1)
    process_deadlines(now=datetime.combine(c2.due_date, datetime.min.time(), tzinfo=ADDIS) + timedelta(days=7))
    ob1_c2.refresh_from_db()
    assert ob1_c2.status == Obligation.Status.COVERED
    assert ob1_c2.fee_applied == Decimal("50.00")
    assert ShortfallCover.objects.filter(
        obligation=ob1_c2, source=ShortfallCover.Source.GUARANTOR, amount=Decimal("1000.00")
    ).exists()
    assert LedgerEntry.objects.filter(group=group, kind=LedgerEntry.Kind.FEE).count() == 0
    payout.close_cycle(c2.id, actor=u1)
    res_c2 = ledger.reconcile(group)
    assert res_c2.drift == Decimal("0.00")
    assert res_c2.uncollected_guarantor_cover == Decimal("1000.00")

    # Regression (a): guarantor-covered member paying on time in cycle 3 must NOT receive a holdback RELEASE.
    c3 = Cycle.objects.get(group=group, number=3)
    _pay_cycle_on_time(c3, (u1, u2, u3), "gc")
    m1 = Membership.objects.get(group=group, user=u1)
    assert ledger.member_holdback_balance(group, m1) == Decimal("0.00")
    assert not LedgerEntry.objects.filter(group=group, membership=m1, kind=LedgerEntry.Kind.RELEASE).exists()
    payout.close_cycle(c3.id, actor=u1)

    group.refresh_from_db()
    assert group.status == Group.Status.COMPLETED
    assert ledger.balance(group, kind=LedgerEntry.Kind.FEE) == Decimal("0.00")
    assert ledger.balance(group) == Decimal("0.00")
    res_final = ledger.reconcile(group)
    assert res_final.drift == Decimal("0.00")
    assert res_final.uncollected_guarantor_cover == Decimal("1000.00")


def test_second_default_after_guarantor_cover_does_not_use_holdback(db):
    """Regression (b): a repeat default must NOT be covered from a prior guarantor COVER entry."""
    group, (u1, u2, u3, u4) = _setup_active_group(n=4, prefix="48")
    guar_user = _user("+251911480099", "Guarantor2")
    group.refresh_from_db()
    g_obj = guarantor_service.nominate_guarantor(group, u1, guar_user.phone)
    guarantor_service.respond_guarantor(g_obj.id, guar_user, accept=True)
    m1 = Membership.objects.get(group=group, user=u1)

    c1 = Cycle.objects.get(group=group, number=1)
    _pay_cycle_on_time(c1, (u1, u2, u3, u4), "gd2")
    p1 = payout.close_cycle(c1.id, actor=u1)
    assert p1.holdback == Decimal("0.00")

    c2 = Cycle.objects.get(group=group, number=2)
    _pay_cycle_on_time(c2, (u2, u3, u4), "gd2")
    ob1_c2 = Obligation.objects.get(cycle=c2, membership__user=u1)
    process_deadlines(now=datetime.combine(c2.due_date, datetime.min.time(), tzinfo=ADDIS) + timedelta(days=7))
    ob1_c2.refresh_from_db()
    assert ob1_c2.status == Obligation.Status.COVERED
    assert ledger.member_holdback_balance(group, m1) == Decimal("0.00")
    payout.close_cycle(c2.id, actor=u1)

    c3 = Cycle.objects.get(group=group, number=3)
    _pay_cycle_on_time(c3, (u2, u3, u4), "gd2")
    ob1_c3 = Obligation.objects.get(cycle=c3, membership__user=u1)
    process_deadlines(now=datetime.combine(c3.due_date, datetime.min.time(), tzinfo=ADDIS) + timedelta(days=7))
    ob1_c3.refresh_from_db()
    assert ob1_c3.status == Obligation.Status.COVERED
    assert not ShortfallCover.objects.filter(obligation=ob1_c3, source=ShortfallCover.Source.HOLDBACK).exists()
    assert ShortfallCover.objects.filter(
        obligation=ob1_c3, source=ShortfallCover.Source.GUARANTOR, amount=Decimal("1000.00")
    ).exists()
    res = ledger.reconcile(group)
    assert res.drift == Decimal("0.00")
    assert res.uncollected_guarantor_cover == Decimal("2000.00")


def test_normal_holdback_member_gets_expected_release(db):
    """Regression (c): a non-guaranteed early member still receives 300.00 release per on-time cycle."""
    group, (u1, u2, u3) = _setup_active_group(prefix="49")
    m1 = Membership.objects.get(group=group, user=u1)
    c1 = Cycle.objects.get(group=group, number=1)
    _pay_cycle_on_time(c1, (u1, u2, u3), "nh")
    p1 = payout.close_cycle(c1.id, actor=u1)
    assert p1.holdback == Decimal("600.00")
    assert ledger.member_holdback_balance(group, m1) == Decimal("600.00")

    c2 = Cycle.objects.get(group=group, number=2)
    _pay_cycle_on_time(c2, (u1, u2, u3), "nh")
    assert ledger.member_holdback_balance(group, m1) == Decimal("300.00")
    assert LedgerEntry.objects.filter(
        group=group, membership=m1, cycle=c2, kind=LedgerEntry.Kind.RELEASE, amount=Decimal("-300.00")
    ).count() == 1
    payout.close_cycle(c2.id, actor=u1)

    c3 = Cycle.objects.get(group=group, number=3)
    _pay_cycle_on_time(c3, (u1, u2, u3), "nh")
    assert ledger.member_holdback_balance(group, m1) == Decimal("0.00")
    assert ledger.reconcile(group).drift == Decimal("0.00")


def test_ledger_reconcile_command_ok_and_detects_drift(setup_obligation):
    group, m, ob = setup_obligation()
    out = StringIO()
    call_command("ledger_reconcile", "--group", str(group.id), stdout=out)
    assert "[OK]" in out.getvalue()
    assert "drift=0.00" in out.getvalue()

    # Inject a phantom charge-time fee row to verify reconcile catches drift and exits non-zero.
    ledger.record(group, LedgerEntry.Kind.FEE, Decimal("50.00"), membership=m, cycle=ob.cycle, key="phantom:1")
    assert ledger.reconcile(group).drift == Decimal("50.00")
    out_bad = StringIO()
    with pytest.raises(CommandError, match="non-zero drift"):
        call_command("ledger_reconcile", stdout=out_bad)
    assert "[DRIFT]" in out_bad.getvalue()
    assert "drift=50.00" in out_bad.getvalue()

    with pytest.raises(CommandError, match="Invalid group UUID"):
        call_command("ledger_reconcile", "--group", "not-a-uuid")
    with pytest.raises(CommandError, match="Group not found"):
        call_command("ledger_reconcile", "--group", "00000000-0000-0000-0000-000000000000")
