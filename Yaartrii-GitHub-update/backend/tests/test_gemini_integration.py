"""Automated tests for Phase 2 Gemini AI integration and FastAPI endpoints."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
import httpx2
import pytest

from backend.main import app
from backend.services.gemini_service import (
    GeminiAuthError,
    GeminiConnectionError,
    GeminiModelUnavailableError,
    GeminiQuotaExceededError,
    GeminiService,
    GeminiTimeoutError,
    GeminiUpstreamError,
    get_gemini_service,
)


def _make_fake_client(*, reply_text: str | None = None, side_effect: Exception | None = None) -> MagicMock:
    """Create a mock google-genai Client whose models.generate_content returns or raises."""
    client = MagicMock()
    if side_effect is not None:
        client.models.generate_content.side_effect = side_effect
    else:
        client.models.generate_content.return_value = SimpleNamespace(text=reply_text)
    return client


def _make_api_error(code: int, status: str, message: str) -> genai_errors.APIError:
    """Construct a real google.genai.errors.APIError matching SDK structure."""
    return genai_errors.APIError(
        code=code,
        response_json={"error": {"code": code, "status": status, "message": message}},
    )


@pytest.fixture()
def client() -> TestClient:
    """Return a clean FastAPI TestClient and clear dependency overrides after each test."""
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_health_endpoint_preserved(client: TestClient) -> None:
    """GET /api/health must keep returning 200 OK with expected JSON."""
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "yatrii-ai-backend"}


def test_ai_test_endpoint_returns_generated_reply(client: TestClient) -> None:
    """POST /api/ai/test should accept JSON message and return reply + model."""
    fake_client = _make_fake_client(reply_text="Namaskara! Welcome to Karnataka.")
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(
        api_key="dummy-test-key-not-real",
        model="gemini-3.5-flash-lite",
        client=fake_client,
    )

    response = client.post("/api/ai/test", json={"message": "Greet a traveler to Karnataka"})

    assert response.status_code == 200
    assert response.json() == {
        "reply": "Namaskara! Welcome to Karnataka.",
        "model": "gemini-3.5-flash-lite",
    }
    fake_client.models.generate_content.assert_called_once()


def test_ai_test_rejects_blank_message(client: TestClient) -> None:
    """POST /api/ai/test should reject empty or whitespace-only messages with 422."""
    response = client.post("/api/ai/test", json={"message": "   "})
    assert response.status_code == 422


def test_missing_or_placeholder_api_key_raises_auth_error() -> None:
    """Missing or placeholder GEMINI_API_KEY must raise GeminiAuthError without leaking key."""
    service = GeminiService(api_key="your_gemini_api_key_here", model="gemini-3.5-flash-lite")
    with pytest.raises(GeminiAuthError) as exc_info:
        service.generate_text("Hello")
    assert exc_info.value.status_code == 401
    assert exc_info.value.error_code == "INVALID_API_KEY"


def test_invalid_api_key_error_is_mapped_and_redacted() -> None:
    """Rejected API keys must raise GeminiAuthError and never expose the secret key."""
    secret = "AIzaSySecretKeyShouldNeverLeak12345"
    api_err = _make_api_error(
        400,
        "INVALID_ARGUMENT",
        f"API key not valid. Please pass a valid API key. ({secret})",
    )
    service = GeminiService(
        api_key=secret,
        model="gemini-3.5-flash-lite",
        client=_make_fake_client(side_effect=api_err),
    )

    with pytest.raises(GeminiAuthError) as exc_info:
        service.generate_text("Hello")

    assert secret not in exc_info.value.message
    assert exc_info.value.status_code == 401


@pytest.mark.parametrize(
    ("code", "status", "msg"),
    [
        (404, "NOT_FOUND", "Model models/gemini-old is not found."),
        (503, "UNAVAILABLE", "This model is currently experiencing high demand."),
    ],
)
def test_unavailable_model_mapped(code: int, status: str, msg: str) -> None:
    """404/503 model errors must map to GeminiModelUnavailableError."""
    api_err = _make_api_error(code, status, msg)
    service = GeminiService(
        api_key="dummy-key",
        model="gemini-4-hydrogen",
        client=_make_fake_client(side_effect=api_err),
    )

    with pytest.raises(GeminiModelUnavailableError) as exc_info:
        service.generate_text("Hello")
    assert exc_info.value.status_code == 503
    assert exc_info.value.error_code == "MODEL_UNAVAILABLE"


def test_quota_limit_mapped() -> None:
    """429 RESOURCE_EXHAUSTED must map to GeminiQuotaExceededError."""
    api_err = _make_api_error(429, "RESOURCE_EXHAUSTED", "You exceeded your current quota.")
    service = GeminiService(
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
        client=_make_fake_client(side_effect=api_err),
    )

    with pytest.raises(GeminiQuotaExceededError) as exc_info:
        service.generate_text("Hello")
    assert exc_info.value.status_code == 429
    assert exc_info.value.error_code == "QUOTA_EXCEEDED"


def test_timeout_mapped() -> None:
    """HTTP/SDK timeouts must map to GeminiTimeoutError."""
    timeout_err = httpx2.ReadTimeout("timed out")
    service = GeminiService(
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
        client=_make_fake_client(side_effect=timeout_err),
    )

    with pytest.raises(GeminiTimeoutError) as exc_info:
        service.generate_text("Hello")
    assert exc_info.value.status_code == 504
    assert exc_info.value.error_code == "REQUEST_TIMEOUT"


def test_connection_error_mapped() -> None:
    """Network/DNS connection failures must map to GeminiConnectionError."""
    conn_err = httpx2.ConnectError("[Errno 11001] getaddrinfo failed")
    service = GeminiService(
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
        client=_make_fake_client(side_effect=conn_err),
    )

    with pytest.raises(GeminiConnectionError) as exc_info:
        service.generate_text("Hello")
    assert exc_info.value.status_code == 503
    assert exc_info.value.error_code == "CONNECTION_ERROR"


def test_empty_response_raises_upstream_error() -> None:
    """Empty text from Gemini must raise GeminiUpstreamError."""
    service = GeminiService(
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
        client=_make_fake_client(reply_text="   "),
    )

    with pytest.raises(GeminiUpstreamError) as exc_info:
        service.generate_text("Hello")
    assert exc_info.value.status_code == 502
    assert exc_info.value.error_code == "UPSTREAM_ERROR"


def test_endpoint_returns_safe_json_on_service_error(client: TestClient) -> None:
    """POST /api/ai/test should convert GeminiServiceError into clean HTTP JSON without secrets."""
    secret = "AIzaSyTopSecretKey999"
    api_err = _make_api_error(429, "RESOURCE_EXHAUSTED", f"Quota exceeded for key {secret}")
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(
        api_key=secret,
        model="gemini-3.5-flash-lite",
        client=_make_fake_client(side_effect=api_err),
    )

    response = client.post("/api/ai/test", json={"message": "Plan a trip to Hampi"})

    assert response.status_code == 429
    body = response.json()
    assert body["error_code"] == "QUOTA_EXCEEDED"
    assert secret not in body["detail"]
