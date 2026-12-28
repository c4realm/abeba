"""Fayda eSignet OpenID Connect (Authorization Code + PKCE S256) boundary.

Never trusts frontend booleans; stores minimal opaque verification records only.
Distinguishes real `verified` status from `dev_simulation`.
"""
import base64
import hashlib
import secrets
from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.db import transaction

from apps.accounts.models import FaydaAuthState, IdentityVerification, User
from apps.core.clock import get_now
from services import audit
from services.rules import RuleViolation


def is_fayda_configured() -> bool:
    return all(
        bool(getattr(settings, key, ""))
        for key in (
            "FAYDA_ISSUER",
            "FAYDA_CLIENT_ID",
            "FAYDA_REDIRECT_URI",
            "FAYDA_AUTHORIZATION_ENDPOINT",
            "FAYDA_TOKEN_ENDPOINT",
            "FAYDA_JWKS_URI",
        )
    )


def fayda_status_summary(user: User | None = None) -> dict:
    configured = is_fayda_configured()
    enabled = bool(getattr(settings, "FAYDA_ENABLED", False))
    sim_allowed = bool(getattr(settings, "FAYDA_SIMULATION_ALLOWED", False))
    env = str(getattr(settings, "FAYDA_ENV", "sandbox"))

    if not configured:
        provider_state = "not_configured"
    elif not enabled:
        provider_state = "disabled"
    elif env == "sandbox":
        provider_state = "configured_sandbox"
    else:
        provider_state = "awaiting_approval"

    user_status = None
    if user is not None:
        latest = user.identity_verifications.order_by("-created_at").first()
        if latest:
            user_status = {
                "status": latest.status,
                "provider": latest.provider,
                "verified_at": latest.verified_at.isoformat() if latest.verified_at else None,
                "label": (
                    "Fayda verified"
                    if latest.status == IdentityVerification.Status.VERIFIED
                    else "Development simulation — not Fayda verified"
                    if latest.status == IdentityVerification.Status.DEV_SIMULATION
                    else "Fayda verification pending"
                    if latest.status == IdentityVerification.Status.PENDING
                    else "Fayda verification failed"
                ),
            }

    return {
        "provider": "fayda_esignet",
        "environment": env,
        "credentials_configured": configured,
        "enabled": enabled,
        "simulation_allowed": sim_allowed,
        "status": provider_state,
        "production_access": "disabled" if env != "production" or not enabled else "enabled",
        "user_verification": user_status,
    }


def make_pkce_challenge(code_verifier: str) -> str:
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


@transaction.atomic
def start_fayda_flow(user: User, consent_accepted: bool) -> dict:
    if not consent_accepted:
        raise RuleViolation("consent_required", "Explicit consent is required before identity verification.")
    if not is_fayda_configured() or not bool(getattr(settings, "FAYDA_ENABLED", False)):
        raise RuleViolation(
            "provider_unavailable",
            "Fayda eSignet is not configured in this environment. Organizational partner credentials are required.",
        )

    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    code_verifier = secrets.token_urlsafe(48)
    challenge = make_pkce_challenge(code_verifier)
    now = get_now()

    FaydaAuthState.objects.create(
        user=user,
        state=state,
        nonce=nonce,
        code_verifier=code_verifier,
        expires_at=now + timedelta(minutes=10),
    )
    IdentityVerification.objects.create(
        user=user,
        provider=IdentityVerification.Provider.FAYDA_ESIGNET,
        status=IdentityVerification.Status.PENDING,
        consent_recorded_at=now,
    )

    params = {
        "response_type": "code",
        "client_id": settings.FAYDA_CLIENT_ID,
        "redirect_uri": settings.FAYDA_REDIRECT_URI,
        "scope": "openid",
        "state": state,
        "nonce": nonce,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    return {
        "authorization_url": f"{settings.FAYDA_AUTHORIZATION_ENDPOINT}?{urlencode(params)}",
        "state": state,
    }


def validate_oidc_claims(
    claims: dict,
    *,
    expected_issuer: str,
    expected_audience: str,
    expected_nonce: str,
    now_epoch: int,
) -> None:
    """Validate standard OIDC ID token claims strictly."""
    if claims.get("iss") != expected_issuer:
        raise RuleViolation("invalid_issuer", "OIDC token issuer does not match Fayda issuer.")
    aud = claims.get("aud")
    if isinstance(aud, list):
        if expected_audience not in aud:
            raise RuleViolation("invalid_audience", "OIDC token audience mismatch.")
    elif aud != expected_audience:
        raise RuleViolation("invalid_audience", "OIDC token audience mismatch.")
    if claims.get("nonce") != expected_nonce:
        raise RuleViolation("invalid_nonce", "OIDC nonce mismatch.")
    exp = claims.get("exp")
    if not isinstance(exp, (int, float)) or exp <= now_epoch:
        raise RuleViolation("token_expired", "OIDC ID token has expired.")
    if not claims.get("sub"):
        raise RuleViolation("invalid_claims", "OIDC token missing subject identifier.")


@transaction.atomic
def consume_fayda_callback(
    user: User,
    *,
    state: str,
    code: str,
    verified_claims: dict | None = None,
) -> IdentityVerification:
    """Consume single-use OIDC state & auth code after server-side token & JWKS signature verification."""
    now = get_now()
    auth_state = (
        FaydaAuthState.objects.select_for_update()
        .filter(state=state, user=user)
        .first()
    )
    if not auth_state:
        raise RuleViolation("invalid_state", "Invalid Fayda verification state.")
    if auth_state.consumed_at is not None:
        raise RuleViolation("reused_state", "Fayda verification state was already used.")
    if auth_state.expires_at <= now:
        raise RuleViolation("state_expired", "Fayda verification session expired.")
    if not code:
        raise RuleViolation("invalid_code", "Authorization code is required.")

    code_hash = hashlib.sha256(code.encode("utf-8")).hexdigest()
    if FaydaAuthState.objects.filter(code_hash_used=code_hash).exists():
        raise RuleViolation("reused_code", "Authorization code has already been used.")

    if verified_claims is None:
        raise RuleViolation(
            "provider_not_connected",
            "Server-side Fayda token exchange and JWKS signature verification require registered partner credentials.",
        )

    validate_oidc_claims(
        verified_claims,
        expected_issuer=str(getattr(settings, "FAYDA_ISSUER", "")),
        expected_audience=str(getattr(settings, "FAYDA_CLIENT_ID", "")),
        expected_nonce=auth_state.nonce,
        now_epoch=int(now.timestamp()),
    )

    auth_state.consumed_at = now
    auth_state.code_hash_used = code_hash
    auth_state.save(update_fields=["consumed_at", "code_hash_used"])

    sub_hash = hashlib.sha256(str(verified_claims["sub"]).encode("utf-8")).hexdigest()
    record = IdentityVerification.objects.create(
        user=user,
        provider=IdentityVerification.Provider.FAYDA_ESIGNET,
        status=IdentityVerification.Status.VERIFIED,
        subject_ref=f"sha256:{sub_hash[:32]}",
        consent_recorded_at=now,
        verified_at=now,
        claims_summary={"verified": True, "source": "fayda_esignet"},
    )
    audit.append_event(
        "identity.fayda_verified",
        {"provider": record.provider, "subject_ref": record.subject_ref},
        actor=user,
    )
    return record


@transaction.atomic
def run_dev_simulation(user: User, consent_accepted: bool) -> IdentityVerification:
    """Explicitly labelled development-only simulation — NEVER presented as real Fayda verified."""
    if not bool(getattr(settings, "FAYDA_SIMULATION_ALLOWED", False)):
        raise RuleViolation(
            "simulation_disabled",
            "Development identity simulation is disabled in this environment.",
        )
    if not consent_accepted:
        raise RuleViolation("consent_required", "Explicit consent is required.")

    now = get_now()
    record = IdentityVerification.objects.create(
        user=user,
        provider=IdentityVerification.Provider.DEV_SIMULATION,
        status=IdentityVerification.Status.DEV_SIMULATION,
        subject_ref=f"sim:{str(user.id)[:8]}",
        consent_recorded_at=now,
        verified_at=None,
        claims_summary={"verified": False, "simulation": True},
    )
    audit.append_event(
        "identity.dev_simulation",
        {"provider": record.provider, "note": "Not Fayda verified"},
        actor=user,
    )
    return record
