from datetime import date, timedelta

from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import StudentRegistry, User
from apps.audit.models import AuditEvent
from apps.cycles.models import Cycle, Notice, Obligation
from apps.groups.models import Group, Membership
from apps.money.models import Payment, ShortfallCover
from services import audit
from services import groups as group_service
from services.deadlines import process_deadlines


def _user(phone: str, name: str = "User", role: str = "member") -> User:
    return User.objects.create_user(
        phone,
        "Str0ng-pass-1234",
        full_name=name,
        email=f"{phone[-4:]}@example.com",
        email_verified_at=timezone.now(),
        birth_date=date(2000, 1, 1),
        role=role,
    )


def _client(user: User) -> APIClient:
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def test_lottery_payout_model_draws_once_and_logs_seed(db):
    users = [_user(f"+25191150000{i}", f"U{i}") for i in range(1, 5)]
    org = users[0]
    oc = _client(org)

    r = oc.post(
        "/api/v1/groups/",
        {
            "name": "Lottery Equb",
            "member_count": 4,
            "contribution": "500.00",
            "frequency": "weekly",
            "payout_model": "lottery",
        },
        format="json",
    )
    assert r.status_code == 201 and r.data["payout_model"] == "lottery"
    gid = r.data["id"]
    group = Group.objects.get(pk=gid)
    oc.post(f"/api/v1/groups/{gid}/open-recruiting/")

    for u in users[1:]:
        m_id = _client(u).post(
            "/api/v1/groups/join/", {"invite_code": group.invite_code, "tier_request": "early"}, format="json"
        ).data["id"]
        r_app = oc.post(f"/api/v1/groups/{gid}/members/{m_id}/approve/", {}, format="json")
        # In lottery mode, slots stay unassigned until lock_group draws the lottery.
        assert r_app.status_code == 200 and r_app.data["slot"] is None

    for u in users:
        assert _client(u).post(
            f"/api/v1/groups/{gid}/accept-terms/", {"terms_hash": r.data["terms_hash"]}, format="json"
        ).status_code == 200

    r_lock = oc.post(f"/api/v1/groups/{gid}/lock/")
    assert r_lock.status_code == 200
    seed = r_lock.data["lottery_seed"]
    assert len(seed) == 32

    memberships = list(Membership.objects.filter(group=group, status="approved").order_by("accepted_at", "id"))
    slots = [m.slot for m in memberships]
    assert sorted(slots) == [1, 2, 3, 4]
    assert slots == group_service._lottery_shuffle([1, 2, 3, 4], seed)
    assert AuditEvent.objects.filter(group_id=group.id, action="group.lottery_drawn").count() == 1
    assert audit.verify_chain()[0]


def test_cash_payment_48h_expiry_and_payout_claim_cash_ack(db):
    org = _user("+251911500010", "Org")
    u2 = _user("+251911500011", "M2")
    u3 = _user("+251911500012", "M3")
    group = group_service.create_group(org, "Cash Expiry Group", 3, "500.00", "monthly")
    group_service.open_recruiting(group, org)
    for u in (u2, u3):
        m = group_service.join_group(u, group.invite_code)
        group_service.approve_member(group, org, m.id)
    digest = group.terms.order_by("-version").first().terms_hash
    for u in (org, u2, u3):
        group_service.accept_terms(group, u, digest)
    group_service.lock_group(group, org)
    group_service.start_group(group, org, first_due_date=date(2027, 1, 10))

    c1 = Cycle.objects.get(group=group, number=1)
    ob2 = Obligation.objects.get(cycle=c1, membership__user=u2)

    # Submit cash payment, then pass 48h ack deadline
    r_cash = _client(u2).post(
        f"/api/v1/obligations/{ob2.id}/pay/",
        {"method": "cash"},
        HTTP_IDEMPOTENCY_KEY="cash-exp-1",
        format="json",
    )
    assert r_cash.status_code == 201
    p1 = Payment.objects.get(pk=r_cash.data["id"])

    # Direct organizer approval past deadline fails with 400
    expired_at = p1.ack_deadline_at + timedelta(minutes=1)
    Payment.objects.filter(pk=p1.pk).update(ack_deadline_at=timezone.now() - timedelta(minutes=1))
    r_late_ack = _client(org).post(f"/api/v1/payments/{p1.id}/acknowledge/", {"approve": True}, format="json")
    assert r_late_ack.status_code == 400

    # Deadline job sweeps and marks rejected + sends CASH_EXPIRED notice
    summary = process_deadlines(now=expired_at)
    assert summary["cash_expired"] == 1
    p1.refresh_from_db()
    assert p1.status == Payment.Status.REJECTED
    assert Notice.objects.filter(user=u2, obligation=ob2, kind=Notice.Kind.CASH_EXPIRED).count() == 1

    # Cash ack also works on a COVERED obligation with an unsettled PAYOUT_CLAIM
    ob2.status = Obligation.Status.COVERED
    ob2.save(update_fields=["status"])
    ShortfallCover.objects.create(
        group=group,
        obligation=ob2,
        membership=ob2.membership,
        source=ShortfallCover.Source.PAYOUT_CLAIM,
        amount="500.00",
    )
    r_cash2 = _client(u2).post(
        f"/api/v1/obligations/{ob2.id}/pay/",
        {"method": "cash"},
        HTTP_IDEMPOTENCY_KEY="cash-claim-2",
        format="json",
    )
    assert r_cash2.status_code == 201
    assert _client(org).post(
        f"/api/v1/payments/{r_cash2.data['id']}/acknowledge/", {"approve": True}, format="json"
    ).status_code == 200
    ob2.refresh_from_db()
    assert ob2.status == Obligation.Status.PAID


def test_admin_read_endpoints_anchor_verify_schema_and_seed_commands(db):
    member = _user("+251911500020", "Member")
    admin = _user("+251911500021", "Admin", role="admin")

    # Non-admin blocked from admin list endpoints
    for ep in (
        "/api/v1/admin/disputes/",
        "/api/v1/admin/groups/",
        "/api/v1/admin/users/",
        "/api/v1/admin/security-events/",
        "/api/v1/admin/student-registry/",
    ):
        assert _client(member).get(ep).status_code == 403
        assert _client(admin).get(ep).status_code == 200

    # Admin can add StudentRegistry record via API
    r_reg = _client(admin).post(
        "/api/v1/admin/student-registry/",
        {"student_id": "AAU-777", "full_name": "Test Student", "institution": "AAU", "enrolled_until": "2028-01-01"},
        format="json",
    )
    assert r_reg.status_code == 201 and StudentRegistry.objects.filter(student_id="AAU-777").exists()

    # Audit anchor check
    audit.append_event("test.anchor", {"ok": True}, actor=admin)
    head = audit.head_hash()
    r_ok = _client(admin).get(f"/api/v1/admin/audit/verify/?expected_head={head}")
    assert r_ok.status_code == 200 and r_ok.data["ok"] is True and r_ok.data["anchor_match"] is True
    r_bad = _client(admin).get(f"/api/v1/admin/audit/verify/?expected_head={'0' * 64}")
    assert r_bad.status_code == 200 and r_bad.data["ok"] is False and r_bad.data["anchor_match"] is False

    # OpenAPI schema endpoint
    r_schema = APIClient().get("/api/v1/schema/")
    assert r_schema.status_code == 200 and "paths" in r_schema.json()

    # Seed management commands are idempotent
    call_command("seed_students", defaults=True)
    call_command("seed_students", defaults=True)
    assert StudentRegistry.objects.filter(student_id="AAU-001").exists()

    call_command("seed_demo", password="Demo-Password-1234")
    call_command("seed_demo", password="Demo-Password-1234")
    assert Group.objects.filter(name="Demo Bloom Equb").count() == 1
