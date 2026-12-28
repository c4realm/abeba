"""Addis AI backend proxy (text chat, multi-language, STT, TTS).

The API key lives ONLY in backend env (ADDIS_API_KEY). Never sent to the browser.
Grounded strictly in approved Abeba help content and current Charter defaults.
"""
import base64
import http.client
import json
import secrets
from urllib.parse import urlparse

from django.conf import settings

from services.rules import DEFAULT_RULES, RuleViolation

SUPPORTED_LANGUAGES = (
    {"code": "am", "name": "አማርኛ (Amharic)", "voice_id": "am-hamen"},
    {"code": "en", "name": "English", "voice_id": ""},
    {"code": "om", "name": "Afaan Oromoo", "voice_id": ""},
    {"code": "ti", "name": "ትግርኛ (Tigrinya)", "voice_id": ""},
    {"code": "so", "name": "Soomaali (Somali)", "voice_id": ""},
    {"code": "sid", "name": "Sidaamu Afoo", "voice_id": ""},
    {"code": "wal", "name": "Wolayttatto", "voice_id": ""},
)
SUPPORTED_CODES = {item["code"] for item in SUPPORTED_LANGUAGES}
VOICE_BY_LANG = {item["code"]: item["voice_id"] for item in SUPPORTED_LANGUAGES}

MAX_AUDIO_BYTES = 5 * 1024 * 1024  # 5 MB cap

SYSTEM_PROMPT = (
    "You are Addis AI, the friendly voice and text guide inside Abeba Equb. "
    "Many users are new to smartphones and banking apps, so explain things simply, "
    "warmly, and step by step in the user's chosen language. "
    "Answer using only approved Abeba help content and the current Equb Charter. "
    "Never invent fees, payment confirmations, payouts, legal guarantees, or account data. "
    f"Charter summary: grace period {DEFAULT_RULES['grace_days']} days (no fee); "
    f"cure window {DEFAULT_RULES['cure_days']} days; one-time overdue fee 5% of contribution (cap 10%); "
    "early-recipient premium 2% of pot (shared by Late members with no uncured default); "
    "holdbacks Early 30%, Middle 10%, Late 0%; guarantor replaces holdback; "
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
        "name": "Addis AI",
        "configured": configured,
        "status": "configured" if configured else "not_configured",
        "languages": list(SUPPORTED_LANGUAGES),
        "voice_enabled": configured,
        "note": (
            "Addis AI is ready for voice and text help across Ethiopian languages."
            if configured
            else "Waiting for ADDIS_AI_BASE_URL and ADDIS_API_KEY in backend environment."
        ),
    }


def _validate_https_host(base_url: str) -> tuple[str, int, str]:
    parsed = urlparse(base_url.rstrip("/"))
    if parsed.scheme != "https" or not parsed.hostname:
        raise RuleViolation("provider_unavailable", "ADDIS_AI_BASE_URL must be a valid HTTPS URL.")
    return parsed.hostname, parsed.port or 443, parsed.path.rstrip("/")


def _post_json(path_suffix: str, body_dict: dict) -> tuple[int, str, bytes]:
    if not is_assistant_configured():
        raise RuleViolation(
            "provider_unavailable",
            "Addis AI is not configured yet. Set ADDIS_AI_BASE_URL and ADDIS_API_KEY on the backend.",
        )
    host, port, prefix = _validate_https_host(str(settings.ADDIS_AI_BASE_URL))
    timeout = int(getattr(settings, "ADDIS_AI_TIMEOUT_SECONDS", 25))
    payload = json.dumps(body_dict).encode("utf-8")
    try:
        conn = http.client.HTTPSConnection(host, port, timeout=timeout)
        try:
            conn.request(
                "POST",
                f"{prefix}{path_suffix}",
                body=payload,
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": str(settings.ADDIS_API_KEY),
                },
            )
            resp = conn.getresponse()
            ctype = resp.getheader("Content-Type") or "application/json"
            data = resp.read()
            return resp.status, ctype, data
        finally:
            conn.close()
    except (OSError, http.client.HTTPException, ValueError) as err:
        raise RuleViolation(
            "provider_error",
            "Addis AI is temporarily unavailable. Please try again soon.",
        ) from err


def ask_assistant(
    prompt: str,
    target_language: str = "am",
    conversation_history: list[dict] | None = None,
) -> dict:
    cleaned = prompt.strip()
    if not cleaned:
        raise RuleViolation("invalid_prompt", "Please enter a question.")
    if len(cleaned) > 1000:
        raise RuleViolation("invalid_prompt", "Question is too long (max 1000 characters).")
    lang = target_language if target_language in SUPPORTED_CODES else "am"

    safe_history = []
    for turn in (conversation_history or [])[-6:]:
        if isinstance(turn, dict):
            role = "assistant" if turn.get("role") == "assistant" else "user"
            content = str(turn.get("content", "")).strip()[:600]
            if content:
                safe_history.append({"role": role, "content": content})

    req_body: dict = {
        "prompt": cleaned,
        "target_language": lang,
        "system": SYSTEM_PROMPT,
        "generation_config": {"temperature": 0.25, "maxOutputTokens": 450},
    }
    if safe_history:
        req_body["conversation_history"] = safe_history

    status_code, _, raw_bytes = _post_json("/api/v1/chat_generate", req_body)
    if status_code >= 400:
        raise RuleViolation(
            "provider_error",
            "Addis AI is temporarily unavailable. Please try again soon.",
        )

    try:
        body = json.loads(raw_bytes.decode("utf-8"))
    except ValueError as err:
        raise RuleViolation("provider_error", "Addis AI returned an invalid response.") from err

    reply = ""
    if isinstance(body, dict):
        data = body.get("data") if isinstance(body.get("data"), dict) else body
        for key in ("response_text", "text", "reply", "answer", "message"):
            if isinstance(data.get(key), str) and data[key].strip():
                reply = data[key].strip()
                break
    if not reply:
        raise RuleViolation("provider_error", "Addis AI returned an empty response.")

    return {"reply": reply, "language": lang, "provider": "addis_ai"}


def synthesize_speech(text: str, target_language: str = "am") -> dict:
    """Convert Addis AI reply text into audio via Addis Voices, returning base64 audio or graceful fallback flag."""
    cleaned = text.strip()
    if not cleaned:
        raise RuleViolation("invalid_prompt", "Text is required for speech.")
    lang = target_language if target_language in SUPPORTED_CODES else "am"
    voice_id = VOICE_BY_LANG.get(lang) or "am-hamen"

    if not is_assistant_configured():
        return {"available": False, "fallback": "browser_tts", "language": lang}

    payload = {
        "text": cleaned[:800],
        "language": lang,
        "voiceId": voice_id,
    }
    try:
        status_code, ctype, raw_bytes = _post_json("/api/v1/voice/generations", payload)
    except RuleViolation:
        return {"available": False, "fallback": "browser_tts", "language": lang}

    if status_code >= 400 or not raw_bytes:
        return {"available": False, "fallback": "browser_tts", "language": lang}

    if "audio/" in ctype.lower():
        return {
            "available": True,
            "content_type": ctype.split(";")[0].strip(),
            "audio_base64": base64.b64encode(raw_bytes).decode("ascii"),
            "language": lang,
        }

    # Some responses return JSON containing base64 audio
    try:
        parsed = json.loads(raw_bytes.decode("utf-8"))
        data = parsed.get("data") if isinstance(parsed.get("data"), dict) else parsed
        for key in ("audio", "audio_base64", "audioContent"):
            if isinstance(data.get(key), str) and data[key]:
                return {
                    "available": True,
                    "content_type": "audio/mpeg",
                    "audio_base64": data[key],
                    "language": lang,
                }
    except (ValueError, AttributeError):
        pass

    return {"available": False, "fallback": "browser_tts", "language": lang}


def transcribe_speech(audio_bytes: bytes, filename: str = "audio.webm", language: str = "am") -> dict:
    """Transcribe spoken audio via Addis Scribe STT."""
    if not is_assistant_configured():
        raise RuleViolation("provider_unavailable", "Addis AI voice transcription is not configured.")
    if not audio_bytes:
        raise RuleViolation("invalid_audio", "Audio recording is empty.")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise RuleViolation("invalid_audio", "Audio recording is too large (max 5 MB).")

    lang = target_language if (target_language := language) in SUPPORTED_CODES else "am"
    host, port, prefix = _validate_https_host(str(settings.ADDIS_AI_BASE_URL))
    timeout = int(getattr(settings, "ADDIS_AI_TIMEOUT_SECONDS", 25))
    boundary = f"----AbebaVoice{secrets.token_hex(8)}"
    safe_name = filename.replace('"', "").replace("\n", "").replace("\r", "") or "audio.webm"

    parts = [
        f"--{boundary}\r\n".encode("ascii"),
        f'Content-Disposition: form-data; name="audio"; filename="{safe_name}"\r\n'.encode(),
        b"Content-Type: application/octet-stream\r\n\r\n",
        audio_bytes,
        b"\r\n",
        f"--{boundary}--\r\n".encode("ascii"),
    ]
    body = b"".join(parts)
    req_path = f"{prefix}/api/v1/scribe/transcribe?backend=turbo&language={lang}"

    try:
        conn = http.client.HTTPSConnection(host, port, timeout=timeout)
        try:
            conn.request(
                "POST",
                req_path,
                body=body,
                headers={
                    "Content-Type": f"multipart/form-data; boundary={boundary}",
                    "x-api-key": str(settings.ADDIS_API_KEY),
                },
            )
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8", errors="replace")
        finally:
            conn.close()
    except (OSError, http.client.HTTPException) as err:
        raise RuleViolation("provider_error", "Voice transcription is temporarily unavailable.") from err

    if resp.status >= 400:
        raise RuleViolation("provider_error", "Could not transcribe audio. Please try typing or speaking again.")

    try:
        parsed = json.loads(raw)
        data = parsed.get("data") if isinstance(parsed.get("data"), dict) else parsed
        transcript = ""
        for key in ("text", "transcript", "transcription", "response_text"):
            if isinstance(data.get(key), str) and data[key].strip():
                transcript = data[key].strip()
                break
        if not transcript:
            raise RuleViolation("provider_error", "No speech was heard. Please try again.")
        return {"text": transcript, "language": lang}
    except RuleViolation:
        raise
    except ValueError as err:
        raise RuleViolation("provider_error", "Voice transcription returned an invalid response.") from err
