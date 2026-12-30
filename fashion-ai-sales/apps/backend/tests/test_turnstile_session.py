from __future__ import annotations

import time
from pathlib import Path
from typing import Callable, Optional

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import TurnstileConfig
from app.main import create_app, get_turnstile_service
from app.turnstile import TURNSTILE_SESSION_COOKIE, TurnstileService


def _make_mock_http_client(success: bool) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "siteverify" in str(request.url)
        return httpx.Response(200, json={"success": success})

    return httpx.Client(transport=httpx.MockTransport(handler))


def _make_client_factory(tmp_path: Path) -> Callable[..., TestClient]:
    def _make(
        *,
        secret_key: str = "",
        siteverify_success: bool = True,
        ttl_seconds: int = 3600,
    ) -> TestClient:
        app = create_app(
            db_path=tmp_path / f"turnstile_{time.time_ns()}.db",
            use_agent_harness=False,
            use_orchestrator=False,
        )
        config = TurnstileConfig(secret_key=secret_key, session_ttl_seconds=ttl_seconds)
        service = TurnstileService(config, http_client=_make_mock_http_client(siteverify_success))
        app.dependency_overrides[get_turnstile_service] = lambda: service
        return TestClient(app)

    return _make


@pytest.fixture
def make_client(tmp_path: Path) -> Callable[..., TestClient]:
    return _make_client_factory(tmp_path)


def test_turnstile_disabled_reports_verified_status(make_client: Callable[..., TestClient]) -> None:
    # Arrange
    client = make_client(secret_key="")

    # Act
    response = client.get("/api/auth/turnstile-status")

    # Assert
    assert response.status_code == 200
    assert response.json()["enabled"] is False
    assert response.json()["verified"] is True
    assert "X-Request-ID" in response.headers


def test_turnstile_disabled_allows_chat_without_cookie(make_client: Callable[..., TestClient]) -> None:
    # Arrange
    client = make_client(secret_key="")

    # Act
    response = client.post("/api/chat", json={"session_id": "s1", "message": "tìm áo sơ mi"})

    # Assert
    assert response.status_code == 200


def test_turnstile_enabled_blocks_unverified_chat(make_client: Callable[..., TestClient]) -> None:
    # Arrange
    client = make_client(secret_key="test-secret-key")

    # Act
    response = client.post("/api/chat", json={"session_id": "s2", "message": "tìm áo"})

    # Assert
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "TURNSTILE_SESSION_INVALID"


def test_turnstile_enabled_blocks_unverified_action(make_client: Callable[..., TestClient]) -> None:
    # Arrange
    client = make_client(secret_key="test-secret-key")

    # Act
    response = client.post(
        "/api/actions",
        json={"session_id": "s2", "type": "proceed_to_checkout", "payload": {}},
    )

    # Assert
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "TURNSTILE_SESSION_INVALID"


def test_verify_turnstile_rejects_invalid_challenge_token(make_client: Callable[..., TestClient]) -> None:
    # Arrange
    client = make_client(secret_key="test-secret-key", siteverify_success=False)

    # Act
    response = client.post("/api/auth/verify-turnstile", json={"token": "bad-token"})

    # Assert
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "TURNSTILE_FAILED"


def test_verify_turnstile_once_sets_cookie_for_subsequent_chats(
    make_client: Callable[..., TestClient],
) -> None:
    # Arrange
    call_count = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(200, json={"success": True})

    app = create_app(use_agent_harness=False, use_orchestrator=False)
    service = TurnstileService(
        TurnstileConfig(secret_key="test-secret-key", session_ttl_seconds=3600),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    app.dependency_overrides[get_turnstile_service] = lambda: service
    client = TestClient(app)

    # Act
    verify_res = client.post("/api/auth/verify-turnstile", json={"token": "good-token"})
    status_res = client.get("/api/auth/turnstile-status")
    chat_1 = client.post("/api/chat", json={"session_id": "s-cookie", "message": "tìm áo sơ mi"})
    chat_2 = client.post("/api/chat", json={"session_id": "s-cookie", "message": "ORD-20260101-AAAAAA"})

    # Assert
    assert verify_res.status_code == 200
    assert verify_res.json()["verified"] is True
    assert TURNSTILE_SESSION_COOKIE in verify_res.cookies
    assert status_res.json()["verified"] is True
    assert chat_1.status_code == 200
    assert chat_2.status_code == 200
    assert call_count == 1


@pytest.mark.parametrize(
    "token",
    [
        pytest.param("invalid-no-dot", id="missing-separator"),
        pytest.param("abc.def", id="bad-signature"),
        pytest.param("", id="empty-token"),
        pytest.param(None, id="none-token"),
    ],
)
def test_invalid_session_token_is_rejected(token: Optional[str]) -> None:
    # Arrange
    service = TurnstileService(TurnstileConfig(secret_key="test-secret-key"))

    # Act
    is_valid = service.verify_session_token(token)

    # Assert
    assert is_valid is False


def test_expired_session_token_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    now = int(time.time())
    monkeypatch.setattr("app.turnstile.time.time", lambda: now)
    service = TurnstileService(TurnstileConfig(secret_key="test-secret-key"))
    token, _ = service.create_session_token(ttl_seconds=10)

    # Act
    monkeypatch.setattr("app.turnstile.time.time", lambda: now + 15)
    is_valid = service.verify_session_token(token)

    # Assert
    assert is_valid is False


def test_request_id_header_is_echoed_when_provided(make_client: Callable[..., TestClient]) -> None:
    # Arrange
    client = make_client(secret_key="")

    # Act
    response = client.get("/api/health", headers={"X-Request-ID": "req-abc-123"})

    # Assert
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "req-abc-123"
