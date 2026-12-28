"""Addis AI backend proxy.

The API key lives ONLY in backend env (ADDIS_API_KEY). Never sent to the browser.
Grounded strictly in approved Abeba help content and current Charter defaults.
"""
import http.client
import json
from urllib.parse import urlparse

from django.conf import settings

from services.rules import DEFAULT_RULES, RuleViolation

SYSTEM_PROMPT = (
    "You are Abeba Assistant. Answer clearly and kindly using only approved Abeba help "
    "content and the current Equb Charter. Never invent fees, payment confirmations, payouts, "
    "legal guarantees, or account data. Rules summary: "
    f"grace period {DEFAULT_RULES['grace_days']} days (no fee); cure window {DEFAULT_RULES['cure_days']} days; "
    "one-time overdue fee 5% of contribution (cap 10%); early-recipient premium 2% of pot "
    "(shared by Late members with no uncured default); holdbacks Early 30%, Middle 10%, Late 0%; "
    "annual platform service commission 2% of settled eligible contributions (separate from early premium, "
    "currently disabled pending approval). Require 18+ age and verified email to join."
)


def is_assistant_configured() -> bool:
    return bool(getattr(settings, "ADDIS_AI_BASE_URL", "")) and bool(
        getattr(settings, "ADDIS_API_KEY", "")
    )


def assistant_status_summary() -> dict:
    configured = is_assistant_configured()
    return {
        "provider": "addis_ai",
        "configured": configured,
        "status": "configured" if configured else "not_configured",
        "note": (
            "Ready to answer Abeba Equb questions via backend proxy."
            if configured
            else "Waiting for ADDIS_AI_BASE_URL and ADDIS_API_KEY in backend environment."
        ),
    }


def _validate_https_endpoint(base_url: str) -> tuple[str, int, str]:
    parsed = urlparse(base_url.rstrip("/"))
    if parsed.scheme != "https" or not parsed.hostname:
        raise RuleViolation("provider_unavailable", "ADDIS_AI_BASE_URL must be a valid HTTPS URL.")
    port = parsed.port or 443
    path = f"{parsed.path.rstrip('/')}/api/v1/chat_generate"
    return parsed.hostname, port, path


def ask_assistant(prompt: str, target_language: str = "en") -> dict:
    cleaned = prompt.strip()
    if not cleaned:
        raise RuleViolation("invalid_prompt", "Please enter a question.")
    if len(cleaned) > 1000:
        raise RuleViolation("invalid_prompt", "Question is too long (max 1000 characters).")
    lang = "am" if target_language == "am" else "en"

    if not is_assistant_configured():
        raise RuleViolation(
            "provider_unavailable",
            "Addis AI is not configured yet. Set ADDIS_AI_BASE_URL and ADDIS_API_KEY on the backend.",
        )

    host, port, path = _validate_https_endpoint(str(settings.ADDIS_AI_BASE_URL))
    timeout = int(getattr(settings, "ADDIS_AI_TIMEOUT_SECONDS", 20))
    payload = json.dumps(
        {
            "prompt": cleaned,
            "target_language": lang,
            "system": SYSTEM_PROMPT,
            "generation_config": {"temperature": 0.2, "maxOutputTokens": 400},
        }
    ).encode("utf-8")

    try:
        conn = http.client.HTTPSConnection(host, port, timeout=timeout)
        try:
            conn.request(
                "POST",
                path,
                body=payload,
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": str(settings.ADDIS_API_KEY),
                },
            )
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8")
            if resp.status >= 400:
                raise RuleViolation(
                    "provider_error",
                    "Abeba Assistant is temporarily unavailable. Please try again soon.",
                )
            body = json.loads(raw)
        finally:
            conn.close()
    except RuleViolation:
        raise
    except (OSError, http.client.HTTPException, ValueError) as err:
        raise RuleViolation(
            "provider_error",
            "Abeba Assistant is temporarily unavailable. Please try again soon.",
        ) from err

    reply = ""
    if isinstance(body, dict):
        data = body.get("data") if isinstance(body.get("data"), dict) else body
        for key in ("response_text", "text", "reply", "answer", "message"):
            if isinstance(data.get(key), str) and data[key].strip():
                reply = data[key].strip()
                break
    if not reply:
        raise RuleViolation("provider_error", "Abeba Assistant returned an empty response.")

    return {"reply": reply, "language": lang, "provider": "addis_ai"}
