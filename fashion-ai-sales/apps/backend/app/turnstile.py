from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Optional

import httpx
from fastapi import HTTPException, Request

TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
TURNSTILE_SESSION_COOKIE = "turnstile_session"
DEFAULT_SESSION_TTL_SECONDS = 3600


def is_turnstile_enabled() -> bool:
    """Return True when Turnstile server-side verification is configured."""
    return bool(os.getenv("TURNSTILE_SECRET_KEY", "").strip())


def get_session_ttl_seconds() -> int:
    raw = os.getenv("TURNSTILE_SESSION_TTL_SECONDS", "").strip()
    if raw:
        try:
            value = int(raw)
            if value > 0:
                return value
        except ValueError:
            pass
    return DEFAULT_SESSION_TTL_SECONDS


def _get_signing_key() -> bytes:
    explicit = os.getenv("TURNSTILE_SESSION_SECRET", "").strip()
    if explicit:
        return explicit.encode("utf-8")
    turnstile_secret = os.getenv("TURNSTILE_SECRET_KEY", "").strip()
    return hashlib.sha256(f"turnstile-session-v1:{turnstile_secret}".encode("utf-8")).digest()


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_turnstile_session_token(ttl_seconds: Optional[int] = None) -> tuple[str, int]:
    """Create a signed stateless session token valid for ttl_seconds."""
    ttl = ttl_seconds if (ttl_seconds is not None and ttl_seconds > 0) else get_session_ttl_seconds()
    payload = {
        "exp": int(time.time()) + ttl,
        "nonce": secrets.token_hex(8),
    }
    payload_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    payload_b64 = _b64url_encode(payload_bytes)
    sig = hmac.new(_get_signing_key(), payload_b64.encode("ascii"), hashlib.sha256).digest()
    sig_b64 = _b64url_encode(sig)
    return f"{payload_b64}.{sig_b64}", ttl


def verify_turnstile_session_token(token: Optional[str]) -> bool:
    """Validate a signed Turnstile session token.

    When TURNSTILE_SECRET_KEY is empty (local dev / CI tests), returns True.
    """
    if not is_turnstile_enabled():
        return True
    if not token or "." not in token:
        return False
    parts = token.split(".", 1)
    if len(parts) != 2:
        return False
    payload_b64, sig_b64 = parts
    try:
        expected_sig = hmac.new(_get_signing_key(), payload_b64.encode("ascii"), hashlib.sha256).digest()
        provided_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return False
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        exp = int(payload.get("exp", 0))
        return exp > int(time.time())
    except Exception:
        return False


def verify_turnstile_token(token: Optional[str], remote_ip: Optional[str] = None) -> bool:
    """Verify Cloudflare Turnstile token server-side.

    When TURNSTILE_SECRET_KEY is empty (local dev / CI tests), verification is skipped.
    """
    secret = os.getenv("TURNSTILE_SECRET_KEY", "").strip()
    if not secret:
        return True
    if not token or not token.strip():
        return False

    payload = {"secret": secret, "response": token.strip()}
    if remote_ip:
        payload["remoteip"] = remote_ip.strip()

    try:
        resp = httpx.post(TURNSTILE_VERIFY_URL, data=payload, timeout=6.0)
        resp.raise_for_status()
        data = resp.json()
        return bool(data.get("success"))
    except Exception:
        return False


def extract_remote_ip(request: Request) -> Optional[str]:
    return request.headers.get("cf-connecting-ip") or (request.client.host if request.client else None)


def is_cookie_secure(request: Request) -> bool:
    env_flag = os.getenv("TURNSTILE_COOKIE_SECURE", "").strip().lower()
    if env_flag in ("1", "true", "yes"):
        return True
    if env_flag in ("0", "false", "no"):
        return False
    forwarded_proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    return forwarded_proto == "https" or request.url.scheme == "https"


def get_session_cookie(request: Request) -> Optional[str]:
    return request.cookies.get(TURNSTILE_SESSION_COOKIE) or request.headers.get("x-turnstile-session")


def require_turnstile_access(request: Request, fallback_token: Optional[str] = None) -> None:
    """Ensure the request has a valid Turnstile session cookie (or valid one-time token)."""
    if not is_turnstile_enabled():
        return
    if verify_turnstile_session_token(get_session_cookie(request)):
        return
    if fallback_token and verify_turnstile_token(fallback_token, remote_ip=extract_remote_ip(request)):
        return
    raise HTTPException(
        status_code=403,
        detail={
            "code": "TURNSTILE_SESSION_INVALID",
            "message": "Phiên xác thực đã hết hạn hoặc chưa được xác thực. Vui lòng xác nhận lại.",
        },
    )
