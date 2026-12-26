from __future__ import annotations

import os
from typing import Optional

import httpx

TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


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
