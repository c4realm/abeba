from datetime import date, datetime, timedelta

from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.audit.models import SecurityEvent
from apps.cycles.models import Cycle, Notice, Obligation
from apps.groups.models import Membership
from services import audit
from services import groups as group_service
from services.deadlines import process_deadlines
from services.ladder import ADDIS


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


def _setup_active_group():
    org = _user("+251911400001", "Org")
    u2 = _user("+251911400002", "M2")
    u3 = _user("+251911400003", "M3")
    group = group_service.create_group(org, "Notice Group", 3, "500.00", "monthly")
    group_service.open_recruiting(group, org)
    for idx, u in enumerate((u2, u3), start=2):
        m = group_service.join_group(u, group.invite_code)
        group_service.approve_member(group, org, m.id, slot=idx)
    group_service.approve_member(group, org, Membership.objects.get(group=group, user=org).id, slot=1)
    digest = group.terms.order_by("-version").first().terms_hash
    for u in (org, u2, u3):
        group_service.accept_terms(group, u, digest)
    group_service.lock_group(group, org)
    group_service.start_group(group, org, first_due_date=date(2027, 1, 10))
    for i, c in enumerate(Cycle.objects.filter(group=group).order_by("number")):
        c.due_date = date(2026, 11, 10) + timedelta(days=30 * i)
        c.save(update_fields=["due_date"])
    return group, org, u2, u3


def test_notices_reminders_and_idempotency(db):
    group, org, u2, _ = _setup_active_group()
    c1 = Cycle.objects.get(group=group, number=1)
    ob2 = Obligation.objects.get(cycle=c1, membership__user=u2)

    mail.outbox.clear()
    # 36 hours before 2026-11-10 23:59:59 -> 48h reminder
    t_48 = datetime(2026, 11, 9, 12, 0, tzinfo=ADDIS)
    process_deadlines(now=t_48)
    process_deadlines(now=t_48 + timedelta(hours=1))
    assert Notice.objects.filter(user=u2, obligation=ob2, kind="reminder_48h").count() == 1

    # 12 hours before deadline -> 24h reminder
    t_24 = datetime(2026, 11, 10, 12, 0, tzinfo=ADDIS)
    process_deadlines(now=t_24)
    assert Notice.objects.filter(user=u2, obligation=ob2, kind="reminder_24h").count() == 1

    # User sees own notices only and can mark read
    r_list = _client(u2).get("/api/v1/notices/")
    assert r_list.status_code == 200 and len(r_list.data["results"]) == 2
    nid = r_list.data["results"][0]["id"]
    assert _client(org).post(f"/api/v1/notices/{nid}/read/").status_code == 404
    assert _client(u2).post(f"/api/v1/notices/{nid}/read/").data["read_at"] is not None


def test_hardship_extension_and_dispute_clock_pause(db):
    group, org, u2, _ = _setup_active_group()
    admin = _user("+251911400099", "Admin", role="admin")
    c1 = Cycle.objects.get(group=group, number=1)
    ob2 = Obligation.objects.get(cycle=c1, membership__user=u2)

    # Only organizer can grant extension up to 3 days
    assert _client(u2).post(f"/api/v1/obligations/{ob2.id}/extend/", {"days": 2}, format="json").status_code == 403
    assert _client(org).post(f"/api/v1/obligations/{ob2.id}/extend/", {"days": 2}, format="json").status_code == 200
    assert _client(org).post(f"/api/v1/obligations/{ob2.id}/extend/", {"days": 2}, format="json").status_code == 400

    # Advance into cure window (due 11-10 + 2 ext + 2 grace = 11-14; 11-15 enters cure)
    process_deadlines(now=datetime(2026, 11, 15, 10, 0, tzinfo=ADDIS))
    ob2.refresh_from_db()
    assert ob2.status == Obligation.Status.CURE

    # Member opens dispute -> pauses clock so cure does NOT expire weeks later
    r_disp = _client(u2).post(
        f"/api/v1/obligations/{ob2.id}/disputes/",
        {"reason": "Bank transfer confirmation delayed."},
        format="json",
    )
    assert r_disp.status_code == 201
    did = r_disp.data["id"]

    process_deadlines(now=datetime(2026, 12, 1, 10, 0, tzinfo=ADDIS))
    ob2.refresh_from_db()
    assert ob2.status == Obligation.Status.CURE and ob2.dispute_open is True

    # Non-admin cannot resolve dispute
    assert (
        _client(org)
        .post(f"/api/v1/admin/disputes/{did}/resolve/", {"outcome": "resolved", "reason": "ok"}, format="json")
        .status_code
        == 403
    )

    # Admin resolves dispute -> resumes clock
    r_res = _client(admin).post(
        f"/api/v1/admin/disputes/{did}/resolve/",
        {"outcome": "resolved", "reason": "Verified bank slip."},
        format="json",
    )
    assert r_res.status_code == 200 and r_res.data["status"] == "resolved"
    ob2.refresh_from_db()
    assert ob2.dispute_open is False


def test_admin_console_and_httponly_refresh_cookie(db):
    group, _, u2, _ = _setup_active_group()
    admin = _user("+251911400088", "Admin", role="admin")

    # Non-admin blocked from admin routes
    assert _client(u2).get("/api/v1/admin/audit/verify/").status_code == 403

    # Admin suspends user & dissolves group with reason
    r_stand = _client(admin).post(
        f"/api/v1/admin/users/{u2.id}/standing/",
        {"standing": "suspended", "reason": "Repeated policy abuse"},
        format="json",
    )
    assert r_stand.status_code == 200 and r_stand.data["standing"] == "suspended"

    r_dis = _client(admin).post(
        f"/api/v1/admin/groups/{group.id}/dissolve/",
        {"reason": "Organizer requested dissolution"},
        format="json",
    )
    assert r_dis.status_code == 200 and r_dis.data["status"] == "dissolved"

    # Audit verify endpoint passes
    r_ver = _client(admin).get("/api/v1/admin/audit/verify/")
    assert r_ver.status_code == 200 and r_ver.data["ok"] is True
    assert r_ver.data["head_hash"] == audit.head_hash()

    # HttpOnly refresh cookie + failed login SecurityEvent
    c = APIClient()
    assert c.post("/api/v1/auth/login/", {"phone": admin.phone, "password": "wrong"}, format="json").status_code == 401
    assert SecurityEvent.objects.filter(event_type="auth.login_failed").count() == 1

    r_login = c.post(
        "/api/v1/auth/login/",
        {"phone": admin.phone, "password": "Str0ng-pass-1234"},
        format="json",
    )
    assert r_login.status_code == 200
    assert "access" in r_login.data and "refresh" not in r_login.data
    assert r_login.cookies["abeba_refresh"]["httponly"] is True

    r_ref = c.post("/api/v1/auth/refresh/")
    assert r_ref.status_code == 200 and "access" in r_ref.data and "refresh" not in r_ref.data

    assert c.post("/api/v1/auth/logout/").status_code == 200
    assert c.post("/api/v1/auth/refresh/").status_code == 401
