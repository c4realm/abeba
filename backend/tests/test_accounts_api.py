from datetime import date

from django.core import mail
from rest_framework.test import APIClient

from apps.accounts.models import User


def _extract_token(body: str) -> str:
    return body.strip().split(": ")[-1]


def test_under_18_rejected_on_register_and_profile(db):
    c = APIClient()
    r = c.post(
        "/api/v1/auth/register/",
        {
            "phone": "+251911220001",
            "full_name": "Young User",
            "birth_date": "2015-01-01",
            "password": "Str0ng-pass-1234",
        },
        format="json",
    )
    assert r.status_code == 400

    assert (
        c.post(
            "/api/v1/auth/register/",
            {"phone": "+251911220002", "full_name": "Adult User", "password": "Str0ng-pass-1234"},
            format="json",
        ).status_code
        == 201
    )
    user = User.objects.get(phone="+251911220002")
    c.force_authenticate(user=user)
    assert c.patch("/api/v1/auth/me/", {"birth_date": "2015-01-01"}, format="json").status_code == 400
    assert c.patch("/api/v1/auth/me/", {"birth_date": "2000-01-01", "role": "admin"}, format="json").status_code == 200
    user.refresh_from_db()
    assert user.birth_date == date(2000, 1, 1) and user.role == "member"


def test_email_verification_single_use_and_reset_on_change(db):
    user = User.objects.create_user(
        "+251911220003", "Str0ng-pass-1234", full_name="Abebe", email="abebe@example.com"
    )
    c = APIClient()
    c.force_authenticate(user=user)
    mail.outbox.clear()
    assert c.post("/api/v1/auth/verify-email/request/").status_code == 200
    assert len(mail.outbox) == 1
    token = _extract_token(mail.outbox[0].body)

    assert APIClient().post("/api/v1/auth/verify-email/confirm/", {"token": token}, format="json").status_code == 200
    user.refresh_from_db()
    assert user.email_verified_at is not None

    # Single-use replay fails
    assert APIClient().post("/api/v1/auth/verify-email/confirm/", {"token": token}, format="json").status_code == 400

    # Changing email clears verification timestamp
    assert c.patch("/api/v1/auth/me/", {"email": "new@example.com"}, format="json").status_code == 200
    user.refresh_from_db()
    assert user.email_verified_at is None


def test_password_reset_single_use_and_no_enumeration(db):
    User.objects.create_user(
        "+251911220004", "Str0ng-pass-1234", full_name="Kebede", email="kebede@example.com"
    )
    c = APIClient()
    mail.outbox.clear()
    r1 = c.post("/api/v1/auth/password-reset/request/", {"identifier": "+251999999999"}, format="json")
    assert r1.status_code == 200
    assert len(mail.outbox) == 0

    r2 = c.post("/api/v1/auth/password-reset/request/", {"identifier": "+251911220004"}, format="json")
    assert r2.status_code == 200
    assert len(mail.outbox) == 1
    token = _extract_token(mail.outbox[0].body)

    assert (
        c.post(
            "/api/v1/auth/password-reset/confirm/",
            {"token": token, "password": "New-Str0ng-pass-5678"},
            format="json",
        ).status_code
        == 200
    )
    assert (
        c.post(
            "/api/v1/auth/password-reset/confirm/",
            {"token": token, "password": "Another-pass-5678"},
            format="json",
        ).status_code
        == 400
    )
    assert c.post("/api/v1/auth/login/", {"phone": "+251911220004", "password": "New-Str0ng-pass-5678"},
                  format="json").status_code == 200
