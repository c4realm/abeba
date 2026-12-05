from datetime import date

from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.cycles.models import Obligation
from apps.money.models import LedgerEntry, Payment
from services import audit, ledger
from services import groups as group_service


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


def _active_three_member_group():
    org = _user("+251911200001", "Org")
    u2 = _user("+251911200002", "M2")
    u3 = _user("+251911200003", "M3")
    group = group_service.create_group(org, "Pay Group", 3, "1000.00", "monthly")
    group_service.open_recruiting(group, org)
    m2 = group_service.join_group(u2, group.invite_code, tier_request="middle")
    m3 = group_service.join_group(u3, group.invite_code, tier_request="late")
    group_service.approve_member(group, org, m2.id)
    group_service.approve_member(group, org, m3.id)
    digest = group.terms.order_by("-version").first().terms_hash
    for u in (org, u2, u3):
        group_service.accept_terms(group, u, digest)
    group_service.lock_group(group, org)
    group_service.start_group(group, org)
    return group, org, u2, u3


def test_sandbox_payment_idempotent_and_idor_protected(db):
    group, org, u2, u3 = _active_three_member_group()
    ob = Obligation.objects.get(cycle__group=group, cycle__number=1, membership__user=u2)

    # Another member cannot pay someone else's obligation (404)
    r_idor = _client(u3).post(
        f"/api/v1/obligations/{ob.id}/pay/",
        {"method": "sandbox"},
        HTTP_IDEMPOTENCY_KEY="idor-key-1",
        format="json",
    )
    assert r_idor.status_code == 404

    # Sandbox failure does not settle obligation or write ledger entry
    r_fail = _client(u2).post(
        f"/api/v1/obligations/{ob.id}/pay/",
        {"method": "sandbox", "simulate_failure": True},
        HTTP_IDEMPOTENCY_KEY="fail-key-1",
        format="json",
    )
    assert r_fail.status_code == 201 and r_fail.data["status"] == "failed"
    ob.refresh_from_db()
    assert ob.status == Obligation.Status.SCHEDULED

    # Sandbox success confirms once; same Idempotency-Key returns 200 with no duplicate ledger row
    r1 = _client(u2).post(
        f"/api/v1/obligations/{ob.id}/pay/",
        {"method": "sandbox"},
        HTTP_IDEMPOTENCY_KEY="pay-ob-1",
        format="json",
    )
    r2 = _client(u2).post(
        f"/api/v1/obligations/{ob.id}/pay/",
        {"method": "sandbox"},
        HTTP_IDEMPOTENCY_KEY="pay-ob-1",
        format="json",
    )
    assert r1.status_code == 201 and r2.status_code == 200
    assert r1.data["id"] == r2.data["id"]
    assert LedgerEntry.objects.filter(group=group, kind="contribution").count() == 1
    assert str(ledger.balance(group)) == "1000.00"
    assert audit.verify_chain()[0]


def test_cash_payment_requires_ack_and_blocks_self_ack(db):
    group, org, u2, u3 = _active_three_member_group()
    ob2 = Obligation.objects.get(cycle__group=group, cycle__number=1, membership__user=u2)

    r_sub = _client(u2).post(
        f"/api/v1/obligations/{ob2.id}/pay/",
        {"method": "cash"},
        HTTP_IDEMPOTENCY_KEY="cash-ob-2",
        format="json",
    )
    assert r_sub.status_code == 201 and r_sub.data["status"] == "pending_ack"
    pid = r_sub.data["id"]

    # Member cannot self-acknowledge, and another non-organizer member cannot acknowledge
    assert _client(u2).post(f"/api/v1/payments/{pid}/acknowledge/", {"approve": True}, format="json").status_code == 403
    assert _client(u3).post(f"/api/v1/payments/{pid}/acknowledge/", {"approve": True}, format="json").status_code == 403

    # Organizer acknowledges cash -> obligation becomes paid
    r_ack = _client(org).post(f"/api/v1/payments/{pid}/acknowledge/", {"approve": True}, format="json")
    assert r_ack.status_code == 200 and r_ack.data["status"] == "confirmed"
    ob2.refresh_from_db()
    assert ob2.status == Obligation.Status.PAID
    assert Payment.objects.get(pk=pid).confirmed_by == org

    # Organizer's own cash payment must be acknowledged by another active member (no self-ack)
    ob_org = Obligation.objects.get(cycle__group=group, cycle__number=1, membership__user=org)
    r_org = _client(org).post(
        f"/api/v1/obligations/{ob_org.id}/pay/",
        {"method": "cash"},
        HTTP_IDEMPOTENCY_KEY="cash-org-1",
        format="json",
    )
    org_pid = r_org.data["id"]
    r_self = _client(org).post(f"/api/v1/payments/{org_pid}/acknowledge/", {"approve": True}, format="json")
    assert r_self.status_code == 403
    r_other = _client(u2).post(f"/api/v1/payments/{org_pid}/acknowledge/", {"approve": True}, format="json")
    assert r_other.status_code == 200


def test_restricted_user_can_pay_and_restores_standing_plus_ledger_endpoint(db):
    group, org, u2, _ = _active_three_member_group()
    ob = Obligation.objects.get(cycle__group=group, cycle__number=1, membership__user=u2)
    ob.status = Obligation.Status.DEFAULTED
    ob.fee_applied = "50.00"
    ob.save()
    u2.standing = User.Standing.RESTRICTED
    u2.save()

    r = _client(u2).post(
        f"/api/v1/obligations/{ob.id}/pay/",
        {"method": "sandbox"},
        HTTP_IDEMPOTENCY_KEY="cure-default-1",
        format="json",
    )
    assert r.status_code == 201 and r.data["amount"] == "1050.00"
    u2.refresh_from_db()
    assert u2.standing == User.Standing.GOOD

    r_led = _client(u2).get(f"/api/v1/groups/{group.id}/ledger/")
    assert r_led.status_code == 200
    assert r_led.data["summary"]["member"]["contributed"] == "1000.00"
