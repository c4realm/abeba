"""Payment provider adapter interface (Telebirr, CBE Birr, eBirr) with sandbox-first boundaries.

No real-money collection occurs unless explicit credentials and merchant approvals are configured.
"""
import hashlib
import hmac
import json
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from django.conf import settings
from django.db import transaction

from apps.core.clock import get_now
from apps.money.models import Payment, ProviderEvent
from services import audit
from services.payments import _confirm_obligation_payment
from services.rules import RuleViolation


@dataclass(frozen=True)
class PaymentInitiation:
    provider: str
    reference: str
    provider_reference: str
    normalized_state: str
    configured: bool
    checkout_url: str | None = None
    message: str = ""


@dataclass(frozen=True)
class PaymentVerification:
    provider: str
    reference: str
    provider_reference: str
    normalized_state: str
    amount: Decimal | None = None
    currency: str = "ETB"
    verified: bool = False
    message: str = ""


@dataclass(frozen=True)
class VerifiedWebhook:
    provider: str
    event_id: str
    reference: str
    provider_reference: str
    normalized_state: str
    amount: Decimal
    currency: str
    payload_hash: str


class PaymentProvider(Protocol):
    provider_name: str

    def is_configured(self) -> bool: ...

    def status_summary(self) -> dict: ...

    def initiate(
        self,
        *,
        reference: str,
        amount: Decimal,
        currency: str,
        payer_phone: str,
    ) -> PaymentInitiation: ...

    def verify(
        self,
        *,
        reference: str,
        provider_reference: str | None = None,
    ) -> PaymentVerification: ...

    def verify_webhook(
        self,
        *,
        raw_body: bytes,
        headers: Mapping[str, str],
    ) -> VerifiedWebhook: ...


def _verify_hmac_sha256(secret: str, raw_body: bytes, signature: str) -> bool:
    if not secret or not signature:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature.strip().lower())


class _BaseConfiguredAdapter:
    provider_name: str = ""
    enabled_setting: str = ""
    env_setting: str = ""
    url_setting: str = ""
    required_settings: tuple[str, ...] = ()
    webhook_secret_setting: str = ""
    signature_header: str = "X-Webhook-Signature"
    approval_note: str = ""

    def is_enabled(self) -> bool:
        return bool(getattr(settings, self.enabled_setting, False))

    def is_configured(self) -> bool:
        return all(bool(getattr(settings, key, "")) for key in self.required_settings)

    def environment(self) -> str:
        return str(getattr(settings, self.env_setting, "sandbox"))

    def status_summary(self) -> dict:
        enabled = self.is_enabled()
        configured = self.is_configured()
        env = self.environment()
        if not configured:
            state = "not_configured"
        elif not enabled:
            state = "disabled"
        elif env == "sandbox":
            state = "configured_sandbox"
        else:
            state = "awaiting_approval"
        last_event = (
            ProviderEvent.objects.filter(provider=self.provider_name)
            .order_by("-processed_at")
            .values_list("processed_at", flat=True)
            .first()
        )
        return {
            "provider": self.provider_name,
            "environment": env,
            "credentials_configured": configured,
            "enabled": enabled,
            "status": state,
            "production_access": "disabled" if env != "production" or not enabled else "enabled",
            "last_webhook_at": last_event.isoformat() if last_event else None,
            "note": self.approval_note,
        }

    def initiate(
        self,
        *,
        reference: str,
        amount: Decimal,
        currency: str,
        payer_phone: str,
    ) -> PaymentInitiation:
        if not self.is_configured() or not self.is_enabled():
            raise RuleViolation(
                "provider_unavailable",
                f"{self.provider_name} is not configured or enabled in this environment.",
            )
        # Real outbound HTTP initiation requires verified merchant sandbox credentials.
        raise RuleViolation(
            "provider_not_connected",
            f"{self.provider_name} live/sandbox HTTP transport awaits verified merchant credentials.",
        )

    def verify(
        self,
        *,
        reference: str,
        provider_reference: str | None = None,
    ) -> PaymentVerification:
        if not self.is_configured() or not self.is_enabled():
            return PaymentVerification(
                provider=self.provider_name,
                reference=reference,
                provider_reference=provider_reference or "",
                normalized_state=Payment.NormalizedState.PENDING,
                verified=False,
                message=f"{self.provider_name} verification is not configured.",
            )
        return PaymentVerification(
            provider=self.provider_name,
            reference=reference,
            provider_reference=provider_reference or "",
            normalized_state=Payment.NormalizedState.PENDING,
            verified=False,
            message="Awaiting authoritative provider status query with merchant credentials.",
        )

    def verify_webhook(self, *, raw_body: bytes, headers: Mapping[str, str]) -> VerifiedWebhook:
        secret = str(getattr(settings, self.webhook_secret_setting, ""))
        if not secret:
            raise RuleViolation("provider_unavailable", f"{self.provider_name} webhook secret is not configured.")
        sig = headers.get(self.signature_header, "") or headers.get(self.signature_header.lower(), "")
        if not _verify_hmac_sha256(secret, raw_body, sig):
            raise RuleViolation("invalid_signature", "Invalid webhook signature.")
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as err:
            raise RuleViolation("invalid_payload", "Malformed webhook JSON payload.") from err

        required = ("event_id", "reference", "status", "amount", "currency")
        if not all(k in payload for k in required):
            raise RuleViolation("invalid_payload", "Webhook payload missing required fields.")

        status = str(payload["status"]).upper()
        if status not in Payment.NormalizedState.values:
            raise RuleViolation("invalid_payload", "Unsupported provider payment status.")

        try:
            amount = Decimal(str(payload["amount"])).quantize(Decimal("0.01"))
        except Exception as err:
            raise RuleViolation("invalid_payload", "Invalid webhook amount.") from err

        return VerifiedWebhook(
            provider=self.provider_name,
            event_id=str(payload["event_id"])[:128],
            reference=str(payload["reference"])[:64],
            provider_reference=str(payload.get("provider_reference", ""))[:128],
            normalized_state=status,
            amount=amount,
            currency=str(payload["currency"]).upper()[:3],
            payload_hash=hashlib.sha256(raw_body).hexdigest(),
        )


class TelebirrAdapter(_BaseConfiguredAdapter):
    provider_name = "telebirr"
    enabled_setting = "TELEBIRR_ENABLED"
    env_setting = "TELEBIRR_ENV"
    url_setting = "TELEBIRR_BASE_URL"
    required_settings = ("TELEBIRR_BASE_URL", "TELEBIRR_APP_ID", "TELEBIRR_APP_SECRET", "TELEBIRR_MERCHANT_CODE")
    webhook_secret_setting = "TELEBIRR_WEBHOOK_SECRET"  # noqa: S105
    approval_note = "Requires official Ethio telecom Telebirr developer merchant credentials."


class CbeBirrAdapter(_BaseConfiguredAdapter):
    provider_name = "cbe_birr"
    enabled_setting = "CBE_BIRR_ENABLED"
    env_setting = "CBE_BIRR_ENV"
    url_setting = "CBE_BIRR_GATEWAY_URL"
    required_settings = ("CBE_BIRR_GATEWAY_URL", "CBE_BIRR_MERCHANT_ID", "CBE_BIRR_API_KEY")
    webhook_secret_setting = "CBE_BIRR_WEBHOOK_SECRET"  # noqa: S105
    approval_note = "Requires approved CBE Birr or licensed gateway (e.g. SantimPay) merchant sandbox."


class EBirrAdapter(_BaseConfiguredAdapter):
    provider_name = "ebirr"
    enabled_setting = "EBIRR_ENABLED"
    env_setting = "EBIRR_ENV"
    url_setting = "EBIRR_BASE_URL"
    required_settings = ("EBIRR_BASE_URL", "EBIRR_API_KEY", "EBIRR_MERCHANT_ID")
    webhook_secret_setting = "EBIRR_WEBHOOK_SECRET"  # noqa: S105
    approval_note = "Disabled until official eBirr sandbox documentation and credentials are verified."


ADAPTERS: dict[str, PaymentProvider] = {
    "telebirr": TelebirrAdapter(),
    "cbe_birr": CbeBirrAdapter(),
    "ebirr": EBirrAdapter(),
}


def get_adapter(provider: str) -> PaymentProvider:
    adapter = ADAPTERS.get(provider)
    if not adapter:
        raise RuleViolation("not_found", f"Unsupported payment provider: {provider}")
    return adapter


def list_provider_statuses() -> list[dict]:
    return [adapter.status_summary() for adapter in ADAPTERS.values()]


@transaction.atomic
def process_verified_provider_event(event: VerifiedWebhook) -> tuple[Payment | None, bool]:
    """Process a previously authenticated & signature-verified provider webhook atomically.

    Enforces:
    - duplicate event replay protection via unique (provider, event_id)
    - row-level locking on Payment and Obligation
    - exact reference, currency, and amount matching
    - single valid state transition and idempotent ledger booking
    """
    existing_event = ProviderEvent.objects.filter(
        provider=event.provider, event_id=event.event_id
    ).first()
    if existing_event:
        payment = Payment.objects.filter(reference=event.reference).first()
        return payment, False

    payment = (
        Payment.objects.select_for_update()
        .select_related("obligation__cycle__group", "membership__user")
        .filter(reference=event.reference)
        .first()
    )
    if not payment:
        raise RuleViolation("not_found", "Payment reference not found.")

    if payment.currency.upper() != event.currency.upper():
        raise RuleViolation("currency_mismatch", "Webhook currency does not match payment currency.")

    if payment.amount != event.amount:
        raise RuleViolation("amount_mismatch", "Webhook amount does not match payment amount.")

    ProviderEvent.objects.create(
        provider=event.provider,
        event_id=event.event_id,
        reference=event.reference,
        provider_reference=event.provider_reference,
        event_status=event.normalized_state,
        amount=event.amount,
        currency=event.currency,
        payload_hash=event.payload_hash,
    )

    payment.provider = event.provider
    if event.provider_reference:
        payment.provider_reference = event.provider_reference

    now = get_now()
    if event.normalized_state == Payment.NormalizedState.SUCCEEDED:
        if payment.normalized_state != Payment.NormalizedState.SUCCEEDED:
            payment.normalized_state = Payment.NormalizedState.SUCCEEDED
            payment.status = Payment.Status.CONFIRMED
            payment.confirmed_at = now
            payment.save(
                update_fields=["provider", "provider_reference", "normalized_state", "status", "confirmed_at"]
            )
            _confirm_obligation_payment(payment.obligation, payment, now)
            return payment, True
    elif event.normalized_state in (Payment.NormalizedState.FAILED, Payment.NormalizedState.EXPIRED):
        if payment.normalized_state not in (Payment.NormalizedState.SUCCEEDED,):
            payment.normalized_state = event.normalized_state
            payment.status = Payment.Status.FAILED
            payment.save(update_fields=["provider", "provider_reference", "normalized_state", "status"])
            audit.append_event(
                "payment.provider_failed",
                {"payment": str(payment.id), "provider": event.provider, "state": event.normalized_state},
                actor=payment.membership.user,
                group=payment.group,
            )
            return payment, True
    elif event.normalized_state == Payment.NormalizedState.REVERSED:
        payment.normalized_state = Payment.NormalizedState.REVERSED
        payment.status = Payment.Status.REJECTED
        payment.save(update_fields=["provider", "provider_reference", "normalized_state", "status"])
        audit.append_event(
            "payment.provider_reversed",
            {"payment": str(payment.id), "provider": event.provider, "reference": event.reference},
            actor=payment.membership.user,
            group=payment.group,
        )
        return payment, True
    elif event.normalized_state == Payment.NormalizedState.PENDING:
        if payment.normalized_state == Payment.NormalizedState.CREATED:
            payment.normalized_state = Payment.NormalizedState.PENDING
            payment.save(update_fields=["provider", "provider_reference", "normalized_state"])
            return payment, True

    return payment, False
