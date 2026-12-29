"""Tests for annual commission, payment providers, Fayda OIDC, Addis AI, chat, ops, lottery, and data import."""
import hashlib
import hmac
import json
from datetime import date, timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import MagicMock, patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings
from rest_framework.test import APIClient

from apps.accounts.models import FaydaAuthState, IdentityVerification, StudentRegistry, User
from apps.audit.models import EvidenceExport
from apps.core.clock import get_now
from apps.groups.models import Group, MessageReport
from apps.money.models import AnnualCommission, LedgerEntry, Payment, ProviderEvent
from services import assistant, commission, fayda, providers
from services import groups as group_service
from services.rules import RuleViolation


def _make_user(phone, name="Test User", role=User.Role.MEMBER, verified=True):
    now = get_now()
    return User.objects.create_user(
        phone=phone,
        password="StrongPassword123!",
        full_name=name,
        email=f"{phone[-4:]}@example.test",
        email_verified_at=now if verified else None,
        birth_date=date(1998, 1, 1),
        role=role,
    )


def _client_for(user):
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def _active_lottery_group():
    u1 = _make_user("+251911001001", "Selam")
    u2 = _make_user("+251911001002", "Dawit")
    u3 = _make_user("+251911001003", "Hana")
    g = group_service.create_group(
        u1,
        "Lottery Test Circle",
        3,
        Decimal("1000.00"),
        "monthly",
        payout_model=Group.PayoutModel.LOTTERY,
    )
    group_service.open_recruiting(g, u1)
    m2 = group_service.join_group(u2, g.invite_code)
    m3 = group_service.join_group(u3, g.invite_code)
    group_service.approve_member(g, u1, m2.id)
    group_service.approve_member(g, u1, m3.id)
    digest = g.terms.order_by("-version").first().terms_hash
    for u in (u1, u2, u3):
        group_service.accept_terms(g, u, digest)
    g = group_service.lock_group(g, u1)
    g = group_service.start_group(g, u1)
    return g, (u1, u2, u3)


# --- 1. Annual 2% Platform Commission ---
def test_annual_commission_pure_calculation_and_guards():
    vol, fee = commission.calculate_annual_platform_commission([Decimal("1000.00")] * 12)
    assert vol == Decimal("12000.00")
    assert fee == Decimal("240.00")

    vol_r, fee_r = commission.calculate_annual_platform_commission([Decimal("333.33")])
    assert vol_r == Decimal("333.33")
    assert fee_r == Decimal("6.67")

    with pytest.raises(TypeError):
        commission.calculate_annual_platform_commission([1000.0])  # type: ignore[list-item]
    with pytest.raises(ValueError):
        commission.calculate_annual_platform_commission([Decimal("-10.00")])


@pytest.mark.django_db
def test_annual_commission_excludes_non_eligible_and_preview_by_default():
    g, (u1, _, _) = _active_lottery_group()
    ob = g.cycles.first().obligations.get(membership__user=u1)
    c = _client_for(u1)

    res = c.post(
        f"/api/v1/obligations/{ob.id}/pay/",
        {"method": "sandbox"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="comm-pay-1",
    )
    assert res.status_code in (200, 201)

    LedgerEntry.objects.create(
        group=g, membership=ob.membership, kind=LedgerEntry.Kind.PREMIUM, amount=Decimal("60.00")
    )
    LedgerEntry.objects.create(
        group=g, membership=ob.membership, kind=LedgerEntry.Kind.PAYOUT, amount=Decimal("-3000.00")
    )
    LedgerEntry.objects.create(
        group=g,
        membership=ob.membership,
        kind=LedgerEntry.Kind.CONTRIBUTION,
        amount=Decimal("500.00"),
        idempotency_key="cover:x",
    )

    est = c.get("/api/v1/me/commission/").json()["estimate"]
    assert est["eligible_volume"] == "1000.00"
    assert est["estimated_commission"] == "20.00"
    assert est["collection_enabled"] is False

    start, end = commission.default_annual_window()
    rec1, created1 = commission.snapshot_annual_commission(u1, start, end)
    rec2, created2 = commission.snapshot_annual_commission(u1, start, end)
    assert created1 is True
    assert created2 is False
    assert rec1.id == rec2.id
    assert rec1.status == AnnualCommission.Status.PREVIEW

    admin = _make_user("+251911001999", "Finance", role=User.Role.FINANCE_REVIEWER)
    adm_resp = _client_for(admin).get("/api/v1/admin/commissions/")
    assert adm_resp.status_code == 200
    assert len(adm_resp.json()["results"]) == 1


# --- 2. Payment Providers & Webhook Verification ---
@pytest.mark.django_db
def test_payment_providers_status_and_webhook_security():
    user = _make_user("+251911002001")
    client = _client_for(user)
    resp = client.get("/api/v1/payments/providers/")
    assert resp.status_code == 200
    names = {p["provider"]: p["status"] for p in resp.json()["providers"]}
    assert set(names.keys()) == {"telebirr", "cbe_birr", "ebirr"}
    assert names["ebirr"] == "not_configured"

    g, (u1, u2, _) = _active_lottery_group()
    ob = g.cycles.first().obligations.get(membership__user=u1)
    ob2 = g.cycles.first().obligations.get(membership__user=u2)
    pay = Payment.objects.create(
        group=g,
        obligation=ob,
        membership=ob.membership,
        method=Payment.Method.TELEBIRR,
        amount=Decimal("1000.00"),
        status=Payment.Status.PENDING_ACK,
        normalized_state=Payment.NormalizedState.PENDING,
        idempotency_key="tb-init-1",
        reference="TB-REF-001",
    )
    pay2 = Payment.objects.create(
        group=g,
        obligation=ob2,
        membership=ob2.membership,
        method=Payment.Method.CBE_BIRR,
        amount=Decimal("1000.00"),
        status=Payment.Status.PENDING_ACK,
        normalized_state=Payment.NormalizedState.CREATED,
        idempotency_key="cbe-init-1",
        reference="CBE-REF-001",
    )

    secret = "whsec_test_only_12345"
    payload = {
        "event_id": "evt-100",
        "reference": "TB-REF-001",
        "provider_reference": "TELEBIRR-999",
        "status": "SUCCEEDED",
        "amount": "1000.00",
        "currency": "ETB",
    }
    raw = json.dumps(payload).encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()

    anon = APIClient()
    with override_settings(TELEBIRR_WEBHOOK_SECRET=secret, CBE_BIRR_WEBHOOK_SECRET=secret):
        bad = anon.post(
            "/api/v1/payments/webhooks/telebirr/",
            data=raw,
            content_type="application/json",
            HTTP_X_WEBHOOK_SIGNATURE="deadbeef",
        )
        assert bad.status_code == 403

        wrong_amt = json.dumps({**payload, "event_id": "evt-amt", "amount": "500.00"}).encode("utf-8")
        sig_amt = hmac.new(secret.encode("utf-8"), wrong_amt, hashlib.sha256).hexdigest()
        r_amt = anon.post(
            "/api/v1/payments/webhooks/telebirr/",
            data=wrong_amt,
            content_type="application/json",
            HTTP_X_WEBHOOK_SIGNATURE=sig_amt,
        )
        assert r_amt.status_code == 400

        ok = anon.post(
            "/api/v1/payments/webhooks/telebirr/",
            data=raw,
            content_type="application/json",
            HTTP_X_WEBHOOK_SIGNATURE=sig,
        )
        assert ok.status_code == 200
        assert ok.json()["processed"] is True
        pay.refresh_from_db()
        assert pay.normalized_state == Payment.NormalizedState.SUCCEEDED
        assert pay.status == Payment.Status.CONFIRMED

        replay = anon.post(
            "/api/v1/payments/webhooks/telebirr/",
            data=raw,
            content_type="application/json",
            HTTP_X_WEBHOOK_SIGNATURE=sig,
        )
        assert replay.status_code == 200
        assert replay.json()["processed"] is False
        assert ProviderEvent.objects.filter(provider="telebirr", event_id="evt-100").count() == 1

        # FAILED & REVERSED lifecycle transitions
        for idx, state in enumerate(("PENDING", "FAILED", "REVERSED")):
            ev_raw = json.dumps(
                {
                    "event_id": f"evt-cbe-{idx}",
                    "reference": "CBE-REF-001",
                    "status": state,
                    "amount": "1000.00",
                    "currency": "ETB",
                }
            ).encode("utf-8")
            ev_sig = hmac.new(secret.encode("utf-8"), ev_raw, hashlib.sha256).hexdigest()
            resp_ev = anon.post(
                "/api/v1/payments/webhooks/cbe_birr/",
                data=ev_raw,
                content_type="application/json",
                HTTP_X_WEBHOOK_SIGNATURE=ev_sig,
            )
            assert resp_ev.status_code == 200
        pay2.refresh_from_db()
        assert pay2.normalized_state == Payment.NormalizedState.REVERSED

    # Adapter initiate/verify cleanly report unconfigured state
    tb = providers.get_adapter("telebirr")
    assert tb.verify(reference="TB-REF-001").verified is False
    with pytest.raises(RuleViolation):
        tb.initiate(reference="X", amount=Decimal("100.00"), currency="ETB", payer_phone="+251911000000")


# --- 3. Fayda eSignet OIDC ---
@pytest.mark.django_db
def test_fayda_oidc_validation_and_dev_simulation_distinction():
    user = _make_user("+251911003001")
    client = _client_for(user)

    st = client.get("/api/v1/auth/fayda/status/").json()
    assert st["credentials_configured"] is False

    # Start requires consent and configured provider
    assert client.post("/api/v1/auth/fayda/start/", {"consent_accepted": False}, format="json").status_code == 400
    assert client.post("/api/v1/auth/fayda/start/", {"consent_accepted": True}, format="json").status_code == 400

    with override_settings(
        FAYDA_ENABLED=True,
        FAYDA_ISSUER="https://fayda.test",
        FAYDA_CLIENT_ID="client-1",
        FAYDA_REDIRECT_URI="https://app.test/cb",
        FAYDA_AUTHORIZATION_ENDPOINT="https://fayda.test/auth",
        FAYDA_TOKEN_ENDPOINT="https://fayda.test/token",
        FAYDA_JWKS_URI="https://fayda.test/jwks",
    ):
        started = client.post("/api/v1/auth/fayda/start/", {"consent_accepted": True}, format="json")
        assert started.status_code == 200
        assert "code_challenge_method=S256" in started.json()["authorization_url"]

    ch = fayda.make_pkce_challenge("test-verifier")
    assert len(ch) == 43 and "=" not in ch

    valid_claims = {
        "iss": "https://fayda.test",
        "aud": "client-1",
        "nonce": "n1",
        "exp": 2000,
        "sub": "sub-1",
    }
    fayda.validate_oidc_claims(
        valid_claims,
        expected_issuer="https://fayda.test",
        expected_audience="client-1",
        expected_nonce="n1",
        now_epoch=1000,
    )
    with pytest.raises(RuleViolation, match="issuer"):
        fayda.validate_oidc_claims(
            {**valid_claims, "iss": "https://evil.test"},
            expected_issuer="https://fayda.test",
            expected_audience="client-1",
            expected_nonce="n1",
            now_epoch=1000,
        )
    with pytest.raises(RuleViolation, match="audience"):
        fayda.validate_oidc_claims(
            {**valid_claims, "aud": "wrong"},
            expected_issuer="https://fayda.test",
            expected_audience="client-1",
            expected_nonce="n1",
            now_epoch=1000,
        )
    with pytest.raises(RuleViolation, match="nonce"):
        fayda.validate_oidc_claims(
            {**valid_claims, "nonce": "bad"},
            expected_issuer="https://fayda.test",
            expected_audience="client-1",
            expected_nonce="n1",
            now_epoch=1000,
        )
    with pytest.raises(RuleViolation, match="expired"):
        fayda.validate_oidc_claims(
            {**valid_claims, "exp": 500},
            expected_issuer="https://fayda.test",
            expected_audience="client-1",
            expected_nonce="n1",
            now_epoch=1000,
        )

    with override_settings(FAYDA_SIMULATION_ALLOWED=True):
        sim = client.post("/api/v1/auth/fayda/simulate/", {"consent_accepted": True}, format="json")
        assert sim.status_code == 200
        assert sim.json()["status"] == IdentityVerification.Status.DEV_SIMULATION
        assert "not Fayda verified" in sim.json()["label"]

    now = get_now()
    with override_settings(FAYDA_ISSUER="https://fayda.test", FAYDA_CLIENT_ID="client-1"):
        FaydaAuthState.objects.create(
            user=user,
            state="st-1",
            nonce="n1",
            code_verifier="v1",
            expires_at=now + timedelta(minutes=5),
        )
        claims = {**valid_claims, "exp": int(now.timestamp()) + 300}
        rec = fayda.consume_fayda_callback(user, state="st-1", code="code-1", verified_claims=claims)
        assert rec.status == IdentityVerification.Status.VERIFIED
        with pytest.raises(RuleViolation):
            fayda.consume_fayda_callback(user, state="st-1", code="code-2", verified_claims=claims)


# --- 4. Addis AI Backend Proxy ---
@pytest.mark.django_db
def test_addis_ai_status_and_proxy_guard():
    user = _make_user("+251911004001")
    client = _client_for(user)

    with override_settings(ADDIS_AI_BASE_URL="", ADDIS_API_KEY=""):
        assert client.get("/api/v1/assistant/status/").json()["configured"] is False
        unconf = client.post("/api/v1/assistant/chat/", {"prompt": "How does Equb work?"}, format="json")
        assert unconf.status_code == 400

    fake_resp = MagicMock()
    fake_resp.status = 200
    fake_resp.read.return_value = json.dumps({"data": {"response_text": "Equb is rotating savings."}}).encode("utf-8")
    fake_conn = MagicMock()
    fake_conn.getresponse.return_value = fake_resp

    with override_settings(ADDIS_AI_BASE_URL="https://api.addis.test", ADDIS_API_KEY="k-test"):
        with patch("http.client.HTTPSConnection", return_value=fake_conn):
            ok = client.post(
                "/api/v1/assistant/chat/", {"prompt": "Explain Equb", "language": "en"}, format="json"
            )
            assert ok.status_code == 200
            assert "rotating savings" in ok.json()["reply"]

    with override_settings(ADDIS_AI_BASE_URL="http://insecure.test", ADDIS_API_KEY="k-test"):
        with pytest.raises(RuleViolation):
            assistant.ask_assistant("hi")


# --- 5. Private Group Messages & Group Isolation ---
@pytest.mark.django_db
def test_private_group_messages_isolation_and_moderation():
    g, (u1, u2, _) = _active_lottery_group()
    outsider = _make_user("+251911005099", "Outsider")
    admin = _make_user("+251911005000", "Platform Admin", role=User.Role.ADMIN)

    c1, c2 = _client_for(u1), _client_for(u2)
    c_out, c_admin = _client_for(outsider), _client_for(admin)

    r = c1.post(
        f"/api/v1/groups/{g.id}/messages/",
        {"body": "Welcome!", "is_announcement": True},
        format="json",
    )
    assert r.status_code == 201
    msg_id = r.json()["id"]

    r_bad = c2.post(
        f"/api/v1/groups/{g.id}/messages/",
        {"body": "Fake", "is_announcement": True},
        format="json",
    )
    assert r_bad.status_code == 403

    assert c_out.get(f"/api/v1/groups/{g.id}/messages/").status_code == 403
    assert c_out.post(f"/api/v1/groups/{g.id}/messages/", {"body": "Snooping"}, format="json").status_code == 403

    rep = c2.post(
        f"/api/v1/groups/{g.id}/messages/{msg_id}/report/",
        {"reason": "Testing moderation flow"},
        format="json",
    )
    assert rep.status_code == 201
    assert len(c_admin.get("/api/v1/admin/message-reports/").json()["results"]) == 1
    rev = c_admin.post(
        f"/api/v1/admin/message-reports/{rep.json()['id']}/review/",
        {
            "status": MessageReport.Status.REVIEWED,
            "resolution_note": "Removed by admin",
            "remove_message": True,
        },
        format="json",
    )
    assert rev.status_code == 200
    assert c1.get(f"/api/v1/groups/{g.id}/messages/").json() == []


# --- 6. Lottery Verification, System Admin Ops, Incidents, Evidence Export ---
@pytest.mark.django_db
def test_lottery_verify_and_admin_ops_evidence_export():
    g, (u1, _, _) = _active_lottery_group()
    admin = _make_user("+251911006000", "Sys Admin", role=User.Role.ADMIN)
    c1, c_admin = _client_for(u1), _client_for(admin)

    lv = c1.get(f"/api/v1/groups/{g.id}/lottery-verify/").json()
    assert lv["applicable"] is True
    assert lv["verified"] is True
    assert lv["matches_seed_replay"] is True
    assert lv["has_duplicate_slots"] is False

    assert c1.get("/api/v1/admin/overview/").status_code == 403

    ov = c_admin.get("/api/v1/admin/overview/")
    assert ov.status_code == 200
    body = ov.json()
    assert body["database"]["healthy"] is True
    assert body["audit"]["ok"] is True
    assert "SECRET" not in json.dumps(body).upper()

    inc = c_admin.post(
        "/api/v1/admin/incidents/",
        {
            "title": "Payment review",
            "category": "dispute",
            "severity": "high",
            "summary": "Reviewing delayed payout receipt.",
            "group_id": str(g.id),
        },
        format="json",
    )
    assert inc.status_code == 201
    assert len(c_admin.get("/api/v1/admin/incidents/").json()["results"]) == 1
    exp = c_admin.post(f"/api/v1/admin/incidents/{inc.json()['id']}/export/")
    assert exp.status_code == 200
    assert len(exp.json()["manifest_hash"]) == 64
    assert EvidenceExport.objects.count() == 1

    assert len(c_admin.get("/api/v1/admin/compliance/").json()["results"]) >= 5
    pub = APIClient().get("/api/v1/public/rules/")
    assert pub.status_code == 200
    assert pub.json()["platform_commission"]["annual_rate"] == "0.02"


# --- 7. Private Data Importer ---
@pytest.mark.django_db
def test_private_data_importer_dry_run_idempotent_and_prod_blocked(tmp_path):
    csv_file = tmp_path / "students.csv"
    csv_file.write_text(
        "student_id,full_name,institution,enrolled_until\n"
        "TST-001,Synthetic Student,Addis Ababa University,2027-06-30\n"
        "BAD-ROW,,Invalid,not-a-date\n",
        encoding="utf-8",
    )
    (tmp_path / "doc.jpg").write_bytes(b"fake-image-bytes")

    out_dry = StringIO()
    call_command("import_private_data", path=str(tmp_path), dry_run=True, stdout=out_dry)
    assert "csv_rows_valid=1" in out_dry.getvalue()
    assert "csv_rows_rejected=1" in out_dry.getvalue()
    assert "image_files_inventoried=1" in out_dry.getvalue()
    assert "Synthetic Student" not in out_dry.getvalue()
    assert StudentRegistry.objects.filter(student_id="TST-001").count() == 0

    out_commit1 = StringIO()
    call_command("import_private_data", path=str(tmp_path), commit_local=True, stdout=out_commit1)
    assert "student_registry_created=1" in out_commit1.getvalue()

    out_commit2 = StringIO()
    call_command("import_private_data", path=str(tmp_path), commit_local=True, stdout=out_commit2)
    assert "student_registry_created=0" in out_commit2.getvalue()
    assert "student_registry_updated=1" in out_commit2.getvalue()

    with override_settings(ENVIRONMENT="production"):
        with pytest.raises(CommandError, match="production"):
            call_command("import_private_data", path=str(tmp_path), commit_local=True)

    with pytest.raises(RuleViolation):
        providers.get_adapter("unknown")


# --- 8. Private 1-on-1 Direct Chat, Notifications & Addis AI Voice ---
@pytest.mark.django_db
def test_direct_chat_isolation_unread_badges_and_voice_endpoints():
    g, (u1, u2, _) = _active_lottery_group()
    outsider = _make_user("+251911008099", "Stranger")
    c1, c2, c_out = _client_for(u1), _client_for(u2), _client_for(outsider)

    # Contacts list contains Equb peer, not outsider
    contacts = c1.get("/api/v1/chats/contacts/").json()["results"]
    contact_ids = {c["user_id"] for c in contacts}
    assert str(u2.id) in contact_ids
    assert str(outsider.id) not in contact_ids

    # Outsider cannot DM u1
    assert c_out.post(f"/api/v1/chats/direct/{u1.id}/", {"body": "Spam"}, format="json").status_code == 403
    assert c_out.get(f"/api/v1/chats/direct/{u1.id}/").status_code == 403

    # u1 sends private DM -> u2 sees unread notification count = 1
    sent = c1.post(f"/api/v1/chats/direct/{u2.id}/", {"body": "Selam Dawit!"}, format="json")
    assert sent.status_code == 201
    unread = c2.get("/api/v1/chats/unread/").json()
    assert unread["dm_unread"] == 1
    assert unread["total_unread"] == 1

    # Opening thread marks DM read -> unread drops to 0
    thread = c2.get(f"/api/v1/chats/direct/{u1.id}/").json()["results"]
    assert len(thread) == 1
    assert c2.get("/api/v1/chats/unread/").json()["dm_unread"] == 0

    # Group message triggers group unread notification until marked read
    assert c1.post(f"/api/v1/groups/{g.id}/messages/", {"body": "Meeting at 5"}, format="json").status_code == 201
    assert c2.get("/api/v1/chats/unread/").json()["group_unread"] == 1
    assert c2.post(f"/api/v1/groups/{g.id}/messages/read/").status_code == 200
    assert c2.get("/api/v1/chats/unread/").json()["group_unread"] == 0

    # Addis AI TTS returns graceful fallback when unconfigured; STT rejects missing file
    with override_settings(ADDIS_AI_BASE_URL="", ADDIS_API_KEY=""):
        tts = c1.post("/api/v1/assistant/tts/", {"text": "Selam", "language": "am"}, format="json")
        assert tts.status_code == 200
        assert tts.json()["available"] is False
    stt = c1.post("/api/v1/assistant/stt/", {}, format="multipart")
    assert stt.status_code == 400
    # Verify Addis AI supports Oromo/Tigrinya/Somali language codes
    status_langs = {item["code"] for item in c1.get("/api/v1/assistant/status/").json()["languages"]}
    assert {"am", "en", "om", "ti", "so"}.issubset(status_langs)

    # Mocked Addis AI TTS (binary audio) and STT (multipart transcript)
    tts_resp = MagicMock()
    tts_resp.status = 200
    tts_resp.getheader.return_value = "audio/mpeg"
    tts_resp.read.return_value = b"ID3fakeaudio"
    tts_conn = MagicMock()
    tts_conn.getresponse.return_value = tts_resp

    stt_resp = MagicMock()
    stt_resp.status = 200
    stt_resp.read.return_value = json.dumps({"text": "እቁብ ምንድን ነው?"}).encode()
    stt_conn = MagicMock()
    stt_conn.getresponse.return_value = stt_resp

    with override_settings(ADDIS_AI_BASE_URL="https://api.addis.test", ADDIS_API_KEY="k-test"):
        with patch("http.client.HTTPSConnection", return_value=tts_conn):
            t_ok = c1.post("/api/v1/assistant/tts/", {"text": "ሰላም", "language": "am"}, format="json")
            assert t_ok.status_code == 200
            assert t_ok.json()["available"] is True
            assert t_ok.json()["content_type"] == "audio/mpeg"

        with patch("http.client.HTTPSConnection", return_value=stt_conn):
            from django.core.files.uploadedfile import SimpleUploadedFile

            audio_file = SimpleUploadedFile("q.webm", b"fake-webm-bytes", content_type="audio/webm")
            s_ok = c1.post("/api/v1/assistant/stt/", {"audio": audio_file, "language": "am"}, format="multipart")
            assert s_ok.status_code == 200
            assert s_ok.json()["text"] == "እቁብ ምንድን ነው?"


@pytest.mark.django_db
def test_public_contact_submit_and_admin_only_read():
    anon = APIClient()
    res = anon.post(
        "/api/v1/public/contact/",
        {
            "name": "Test Visitor",
            "phone": "+251911223344",
            "email": "visitor@example.test",
            "category": "complaint",
            "message": "Testing the contact form submission.",
        },
        format="json",
    )
    assert res.status_code == 201
    assert res.json()["category"] == "complaint"

    # Anonymous and ordinary members cannot list submitted complaints
    assert anon.get("/api/v1/admin/contacts/").status_code == 401
    member = _make_user("+251911009100", "Regular Member")
    assert _client_for(member).get("/api/v1/admin/contacts/").status_code == 403

    admin = _make_user("+251911009101", "Ops Admin", role=User.Role.ADMIN)
    listed = _client_for(admin).get("/api/v1/admin/contacts/")
    assert listed.status_code == 200
    assert len(listed.json()["results"]) == 1
