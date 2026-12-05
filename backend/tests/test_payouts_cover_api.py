from datetime import date, datetime, timedelta

from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.cycles.models import Cycle, Obligation
from apps.groups.models import Group, Membership
from apps.money.models import LedgerEntry, Payout, ShortfallCover
from services import audit, ledger
from services import groups as group_service
from services.deadlines import process_deadlines
from services.ladder import ADDIS


def _user(phone: str, name: str = "User") -> User:
    return User.objects.create_user(
        phone,
        "Str0ng-pass-1234",
        full_name=name,
        email=f"{phone[-4:]}@example.com",
        email_verified_at=timezone.now(),
        birth_date=date(2000, 1, 1),
    )


def _client(user: User) -> APIClient:
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def _setup_active_group(n=3, contribution="1000.00", first_due=date(2026, 11, 10)):
    users = [_user(f"+25191130000{i}", f"U{i}") for i in range(1, n + 1)]
    org = users[0]
    group = group_service.create_group(org, "Payout Circle", n, contribution, "monthly")
    group_service.open_recruiting(group, org)
    # Assign slots deterministically: org=slot 1 (early), u2=slot 2 (middle), u3=slot 3 (late)
    org_m = Membership.objects.get(group=group, user=org)
    group_service.approve_member(group, org, org_m.id, slot=1)
    for idx, u in enumerate(users[1:], start=2):
        m = group_service.join_group(u, group.invite_code)
        group_service.approve_member(group, org, m.id, slot=idx)
    digest = group.terms.order_by("-version").first().terms_hash
    for u in users:
        group_service.accept_terms(group, u, digest)
    group_service.lock_group(group, org)
    # Bypass past date check in test by setting start directly if needed, or use future date
    group_service.start_group(group, org, first_due_date=date(2027, 1, 10))
    for i, c in enumerate(Cycle.objects.filter(group=group).order_by("number")):
        c.due_date = date(first_due.year, first_due.month, first_due.day) + timedelta(days=30 * i)
        c.save(update_fields=["due_date"])
    return group, users


def test_full_payout_holdback_release_and_late_bonus(db):
    group, (u1, u2, u3) = _setup_active_group(n=3, contribution="1000.00")

    # Cycle 1: all 3 pay on time -> close Cycle 1 -> u1 (slot 1, early) gets payout with holdback & 2% premium
    c1 = Cycle.objects.get(group=group, number=1)
    for u in (u1, u2, u3):
        ob = Obligation.objects.get(cycle=c1, membership__user=u)
        assert _client(u).post(
            f"/api/v1/obligations/{ob.id}/pay/",
            {"method": "sandbox"},
            HTTP_IDEMPOTENCY_KEY=f"c1-{u.id}",
            format="json",
        ).status_code == 201

    r_close1 = _client(u1).post(f"/api/v1/cycles/{c1.id}/close/")
    assert r_close1.status_code == 200
    # N=3, C=1000: gross=3000, early premium=2%*3000=60, holdback=30%*1000*(3-1)=600, net=2340
    assert r_close1.data["gross"] == "3000.00"
    assert r_close1.data["premium"] == "60.00"
    assert r_close1.data["holdback"] == "600.00"
    assert r_close1.data["net"] == "2340.00"

    # Recipient acknowledges payout receipt
    pid1 = r_close1.data["id"]
    assert _client(u2).post(f"/api/v1/payouts/{pid1}/acknowledge/").status_code == 404
    r_ack1 = _client(u1).post(f"/api/v1/payouts/{pid1}/acknowledge/")
    assert r_ack1.status_code == 200 and r_ack1.data["status"] == "acknowledged"

    # Cycle 2: u1 pays on time -> releases 300.00 holdback!
    c2 = Cycle.objects.get(group=group, number=2)
    m1 = Membership.objects.get(group=group, user=u1)
    for u in (u1, u2, u3):
        ob = Obligation.objects.get(cycle=c2, membership__user=u)
        _client(u).post(
            f"/api/v1/obligations/{ob.id}/pay/",
            {"method": "sandbox"},
            HTTP_IDEMPOTENCY_KEY=f"c2-{u.id}",
            format="json",
        )
    assert str(ledger.member_holdback_balance(group, m1)) == "300.00"
    assert _client(u1).post(f"/api/v1/cycles/{c2.id}/close/").status_code == 200

    # Cycle 3: all pay on time -> u1 releases final 300.00 -> cycle 3 closes -> late bonus (60.00) to u3 -> completed
    c3 = Cycle.objects.get(group=group, number=3)
    for u in (u1, u2, u3):
        ob = Obligation.objects.get(cycle=c3, membership__user=u)
        _client(u).post(
            f"/api/v1/obligations/{ob.id}/pay/",
            {"method": "sandbox"},
            HTTP_IDEMPOTENCY_KEY=f"c3-{u.id}",
            format="json",
        )
    assert str(ledger.member_holdback_balance(group, m1)) == "0.00"
    assert _client(u1).post(f"/api/v1/cycles/{c3.id}/close/").status_code == 200

    group.refresh_from_db()
    assert group.status == Group.Status.COMPLETED
    assert LedgerEntry.objects.filter(group=group, kind="bonus", amount="-60.00").count() == 1
    assert str(ledger.balance(group)) == "0.00"
    assert audit.verify_chain()[0]


def test_guarantor_removes_holdback_and_covers_default_then_holdback_cover(db):
    group, (u1, u2, u3) = _setup_active_group(n=3, contribution="1000.00")
    ext_guarantor = _user("+251911300099", "Guarantor")

    # u1 nominates ext_guarantor; self-nomination blocked
    assert _client(u1).post(
        f"/api/v1/groups/{group.id}/guarantors/", {"phone": u1.phone}, format="json"
    ).status_code == 403
    rg = _client(u1).post(
        f"/api/v1/groups/{group.id}/guarantors/", {"phone": ext_guarantor.phone}, format="json"
    )
    assert rg.status_code == 201
    gid = rg.data["id"]
    assert _client(ext_guarantor).post(
        f"/api/v1/groups/guarantors/{gid}/respond/", {"accept": True}, format="json"
    ).status_code == 200

    c1 = Cycle.objects.get(group=group, number=1)
    for u in (u1, u2, u3):
        ob = Obligation.objects.get(cycle=c1, membership__user=u)
        _client(u).post(
            f"/api/v1/obligations/{ob.id}/pay/",
            {"method": "sandbox"},
            HTTP_IDEMPOTENCY_KEY=f"g-c1-{u.id}",
            format="json",
        )
    r_p1 = _client(u1).post(f"/api/v1/cycles/{c1.id}/close/")
    assert r_p1.data["holdback"] == "0.00" and r_p1.data["net"] == "2940.00"

    # In Cycle 2, u1 misses deadline -> defaults -> guarantor covers automatically in process_deadlines!
    c2 = Cycle.objects.get(group=group, number=2)
    ob_u1_c2 = Obligation.objects.get(cycle=c2, membership__user=u1)
    process_deadlines(now=datetime.combine(c2.due_date, datetime.min.time(), tzinfo=ADDIS) + timedelta(days=7))
    ob_u1_c2.refresh_from_db()
    assert ob_u1_c2.status == Obligation.Status.COVERED
    assert ShortfallCover.objects.filter(obligation=ob_u1_c2, source="guarantor", amount="1000.00").exists()


def test_payout_claim_setoff_and_auto_ack_72h(db):
    group, (u1, u2, u3) = _setup_active_group(n=3, contribution="1000.00")

    # Cycle 1: u1 & u2 pay, u3 defaults -> close Cycle 1 uses payout_claim on u3
    c1 = Cycle.objects.get(group=group, number=1)
    for u in (u1, u2):
        ob = Obligation.objects.get(cycle=c1, membership__user=u)
        _client(u).post(
            f"/api/v1/obligations/{ob.id}/pay/",
            {"method": "sandbox"},
            HTTP_IDEMPOTENCY_KEY=f"s-c1-{u.id}",
            format="json",
        )
    ob3_c1 = Obligation.objects.get(cycle=c1, membership__user=u3)
    ob3_c1.status = Obligation.Status.DEFAULTED
    ob3_c1.save()
    u3.standing = User.Standing.RESTRICTED
    u3.save()

    assert _client(u1).post(f"/api/v1/cycles/{c1.id}/close/").status_code == 200
    assert ShortfallCover.objects.filter(obligation=ob3_c1, source="payout_claim", settled_at__isnull=True).exists()

    # Check 72h auto-acknowledgement on Payout 1
    p1 = Payout.objects.get(cycle=c1)
    process_deadlines(now=p1.paid_at + timedelta(hours=73))
    p1.refresh_from_db()
    assert p1.status == Payout.Status.AUTO_ACKNOWLEDGED

    # Cycle 2: all pay -> close Cycle 2
    c2 = Cycle.objects.get(group=group, number=2)
    for u in (u1, u2, u3):
        ob = Obligation.objects.get(cycle=c2, membership__user=u)
        _client(u).post(
            f"/api/v1/obligations/{ob.id}/pay/",
            {"method": "sandbox"},
            HTTP_IDEMPOTENCY_KEY=f"s-c2-{u.id}",
            format="json",
        )
    assert _client(u1).post(f"/api/v1/cycles/{c2.id}/close/").status_code == 200

    # Cycle 3: all pay -> u3 gets payout with 1000.00 setoff deducted!
    c3 = Cycle.objects.get(group=group, number=3)
    for u in (u1, u2, u3):
        ob = Obligation.objects.get(cycle=c3, membership__user=u)
        _client(u).post(
            f"/api/v1/obligations/{ob.id}/pay/",
            {"method": "sandbox"},
            HTTP_IDEMPOTENCY_KEY=f"s-c3-{u.id}",
            format="json",
        )
    r_p3 = _client(u1).post(f"/api/v1/cycles/{c3.id}/close/")
    assert r_p3.status_code == 200
    assert r_p3.data["setoff"] == "1000.00" and r_p3.data["net"] == "2000.00"
    u3.refresh_from_db()
    assert u3.standing == User.Standing.GOOD
    # u3 had a payout claim default in cycle 1, so u3 should NOT receive late bonus
    assert LedgerEntry.objects.filter(group=group, kind="bonus").count() == 0
    assert audit.verify_chain()[0]
