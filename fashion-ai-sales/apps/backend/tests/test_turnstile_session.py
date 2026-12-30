from __future__ import annotations

import time
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import create_app
from app.turnstile import TURNSTILE_SESSION_COOKIE, create_turnstile_session_token


def _make_client(tmp_path: Path) -> TestClient:
    app = create_app(db_path=tmp_path / "test_turnstile.db", use_agent_harness=False, use_orchestrator=False)
    return TestClient(app)


def test_turnstile_disabled_allows_access_without_verification(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("TURNSTILE_SECRET_KEY", raising=False)
    client = _make_client(tmp_path)

    status = client.get("/api/auth/turnstile-status")
    assert status.status_code == 200
    assert status.json()["enabled"] is False
    assert status.json()["verified"] is True

    chat = client.post("/api/chat", json={"session_id": "s1", "message": "ORD-20260101-AAAAAA"})
    assert chat.status_code == 200


def test_turnstile_enabled_verify_once_grants_session_cookie(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("TURNSTILE_SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("TURNSTILE_SESSION_TTL_SECONDS", "3600")
    client = _make_client(tmp_path)

    # Before verifying: status is unverified and chat/actions are blocked
    status_before = client.get("/api/auth/turnstile-status")
    assert status_before.status_code == 200
    assert status_before.json()["enabled"] is True
    assert status_before.json()["verified"] is False

    blocked_chat = client.post("/api/chat", json={"session_id": "s2", "message": "tìm áo"})
    assert blocked_chat.status_code == 403
    assert blocked_chat.json()["detail"]["code"] == "TURNSTILE_SESSION_INVALID"

    blocked_action = client.post("/api/actions", json={"session_id": "s2", "type": "proceed_to_checkout", "payload": {}})
    assert blocked_action.status_code == 403
    assert blocked_action.json()["detail"]["code"] == "TURNSTILE_SESSION_INVALID"

    # Invalid token fails verification
    with patch("app.main.verify_turnstile_token", return_value=False):
        bad_verify = client.post("/api/auth/verify-turnstile", json={"token": "bad-token"})
    assert bad_verify.status_code == 403
    assert bad_verify.json()["detail"]["code"] == "TURNSTILE_FAILED"

    # Valid token verifies once and sets HttpOnly session cookie
    with patch("app.main.verify_turnstile_token", return_value=True) as mock_verify:
        ok_verify = client.post("/api/auth/verify-turnstile", json={"token": "good-token"})
        assert ok_verify.status_code == 200
        assert ok_verify.json()["verified"] is True
        assert TURNSTILE_SESSION_COOKIE in ok_verify.cookies
        assert mock_verify.call_count == 1

    # Subsequent requests work with cookie and without calling Cloudflare again
    status_after = client.get("/api/auth/turnstile-status")
    assert status_after.status_code == 200
    assert status_after.json()["verified"] is True

    with patch("app.turnstile.verify_turnstile_token") as mock_siteverify:
        chat1 = client.post("/api/chat", json={"session_id": "s2", "message": "ORD-20260101-AAAAAA"})
        chat2 = client.post("/api/chat", json={"session_id": "s2", "message": "ORD-20260101-BBBBBB"})
        assert chat1.status_code == 200
        assert chat2.status_code == 200
        assert mock_siteverify.call_count == 0


def test_turnstile_tampered_or_expired_cookie_rejected(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("TURNSTILE_SECRET_KEY", "test-secret-key")
    client = _make_client(tmp_path)

    client.cookies.set(TURNSTILE_SESSION_COOKIE, "invalid.token")
    res_tampered = client.post("/api/chat", json={"session_id": "s3", "message": "hello"})
    assert res_tampered.status_code == 403
    assert res_tampered.json()["detail"]["code"] == "TURNSTILE_SESSION_INVALID"

    expired_token, _ = create_turnstile_session_token(ttl_seconds=1)
    with patch("app.turnstile.time.time", return_value=time.time() + 10):
        client.cookies.set(TURNSTILE_SESSION_COOKIE, expired_token)
        res_expired = client.post("/api/chat", json={"session_id": "s3", "message": "hello"})
        assert res_expired.status_code == 403
        assert res_expired.json()["detail"]["code"] == "TURNSTILE_SESSION_INVALID"
