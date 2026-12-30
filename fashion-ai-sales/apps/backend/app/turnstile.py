from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import logging
import secrets
import time
from typing import Optional, Tuple

import httpx
from fastapi import Request

from app.config import TurnstileConfig
from app.db.repository import DomainError

logger = logging.getLogger(__name__)

TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
TURNSTILE_SESSION_COOKIE = "turnstile_session"
TURNSTILE_SESSION_HEADER = "x-turnstile-session"


class TurnstileVerificationError(DomainError):
    """Raised when a Cloudflare Turnstile challenge token fails verification."""

    def __init__(self, message: str = "Xác thực bảo mật thất bại. Vui lòng thử lại.") -> None:
        super().__init__(code="TURNSTILE_FAILED", message=message, status_code=403)


class TurnstileSessionError(DomainError):
    """Raised when a request lacks a valid Turnstile session cookie or token."""

    def __init__(
        self,
        message: str = "Phiên xác thực đã hết hạn hoặc chưa được xác thực. Vui lòng xác nhận lại.",
    ) -> None:
        super().__init__(code="TURNSTILE_SESSION_INVALID", message=message, status_code=403)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def extract_remote_ip(request: Request) -> Optional[str]:
    """Extract the client IP address from Cloudflare or direct connection headers."""
    cf_ip = request.headers.get("cf-connecting-ip")
    if cf_ip:
        return cf_ip.strip()
    return request.client.host if request.client else None


def get_session_token_from_request(request: Request) -> Optional[str]:
    """Read the Turnstile session token from HttpOnly cookie or fallback header."""
    return request.cookies.get(TURNSTILE_SESSION_COOKIE) or request.headers.get(TURNSTILE_SESSION_HEADER)


class TurnstileService:
    """Handles Cloudflare Turnstile verification and signed session tokens.

    Args:
        config: Typed Turnstile configuration loaded at app startup.
        http_client: Optional shared ``httpx.Client`` managed by app lifespan.
    """

    def __init__(self, config: TurnstileConfig, http_client: Optional[httpx.Client] = None) -> None:
        self._config = config
        self._http_client = http_client

    @property
    def enabled(self) -> bool:
        """Return True when server-side verification is configured."""
        return self._config.enabled

    @property
    def session_ttl_seconds(self) -> int:
        """Return the configured TTL for verified session tokens in seconds."""
        return self._config.session_ttl_seconds

    def _signing_key(self) -> bytes:
        if self._config.session_secret:
            return self._config.session_secret.encode("utf-8")
        derived = f"turnstile-session-v1:{self._config.secret_key}".encode("utf-8")
        return hashlib.sha256(derived).digest()

    def create_session_token(self, ttl_seconds: Optional[int] = None) -> Tuple[str, int]:
        """Issue a signed, stateless session token.

        Args:
            ttl_seconds: Optional lifetime override in seconds.

        Returns:
            A tuple of ``(signed_token, expires_in_seconds)``.
        """
        ttl = ttl_seconds if (ttl_seconds is not None and ttl_seconds > 0) else self._config.session_ttl_seconds
        payload = {
            "exp": int(time.time()) + ttl,
            "nonce": secrets.token_hex(8),
        }
        payload_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        payload_b64 = _b64url_encode(payload_bytes)
        sig = hmac.new(self._signing_key(), payload_b64.encode("ascii"), hashlib.sha256).digest()
        return f"{payload_b64}.{_b64url_encode(sig)}", ttl

    def verify_session_token(self, token: Optional[str]) -> bool:
        """Validate the signature and expiration of a Turnstile session token.

        Args:
            token: Signed token from cookie or header.

        Returns:
            True when Turnstile is disabled or the token is valid and unexpired.
        """
        if not self.enabled:
            return True
        if not token or "." not in token:
            return False

        payload_b64, sig_b64 = token.split(".", 1)
        try:
            expected_sig = hmac.new(self._signing_key(), payload_b64.encode("ascii"), hashlib.sha256).digest()
            provided_sig = _b64url_decode(sig_b64)
            if not hmac.compare_digest(expected_sig, provided_sig):
                return False
            payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
            exp = int(payload["exp"])
            return exp > int(time.time())
        except (ValueError, TypeError, KeyError, binascii.Error, UnicodeDecodeError):
            logger.warning("Rejected malformed Turnstile session token")
            return False

    def verify_challenge_token(self, token: Optional[str], remote_ip: Optional[str] = None) -> bool:
        """Verify a one-time Cloudflare Turnstile token against ``siteverify``.

        Args:
            token: One-time challenge token submitted by the browser.
            remote_ip: Optional client IP forwarded to Cloudflare.

        Returns:
            True when Turnstile is disabled or Cloudflare accepts the token.
        """
        if not self.enabled:
            return True
        if not token or not token.strip():
            return False

        payload = {"secret": self._config.secret_key, "response": token.strip()}
        if remote_ip:
            payload["remoteip"] = remote_ip.strip()

        try:
            if self._http_client is not None:
                resp = self._http_client.post(TURNSTILE_VERIFY_URL, data=payload)
            else:
                resp = httpx.post(
                    TURNSTILE_VERIFY_URL,
                    data=payload,
                    timeout=self._config.verify_timeout_seconds,
                )
            resp.raise_for_status()
            data = resp.json()
            return bool(data.get("success"))
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Cloudflare Turnstile siteverify request failed: %s", exc)
            return False

    def should_use_secure_cookie(self, request: Request) -> bool:
        """Determine whether the session cookie should carry the ``Secure`` flag."""
        if self._config.cookie_secure is not None:
            return self._config.cookie_secure
        forwarded_proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
        return forwarded_proto == "https" or request.url.scheme == "https"

    def require_access(self, request: Request, fallback_token: Optional[str] = None) -> None:
        """Ensure a request has a valid Turnstile session or one-time challenge token.

        Raises:
            TurnstileSessionError: When verification is enabled and no valid credential is present.
        """
        if not self.enabled:
            return
        if self.verify_session_token(get_session_token_from_request(request)):
            return
        if fallback_token and self.verify_challenge_token(fallback_token, remote_ip=extract_remote_ip(request)):
            return
        raise TurnstileSessionError()
