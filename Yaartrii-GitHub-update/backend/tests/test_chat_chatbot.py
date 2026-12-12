"""Automated tests for Phase 3 Karnataka tourism chatbot, memory, ownership, language, and CORS."""

from __future__ import annotations

from pathlib import Path
import os
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
import httpx2
import pytest

from backend.main import app, get_chat_store
from backend.services.chat_service import TourismChatService, build_context_window
from backend.services.chat_store import ChatMessageRecord, ChatStore
from backend.services.gemini_service import GeminiService, get_gemini_service
from backend.services.language_service import detect_language


def _make_fake_client(*, reply_text: str = "Namaskara! Visit Hampi from October to February.", side_effect: Exception | None = None) -> MagicMock:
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
def temp_db(tmp_path: Path) -> Path:
    """Return an isolated SQLite database path per test."""
    return tmp_path / "test_yatrii_chat.db"


@pytest.fixture()
def client(temp_db: Path) -> TestClient:
    """Return a TestClient wired to an isolated SQLite ChatStore and cleared overrides on exit."""
    app.dependency_overrides[get_chat_store] = lambda: ChatStore(db_path=temp_db)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_session_lifecycle_and_persistent_memory(client: TestClient, temp_db: Path) -> None:
    """Sessions must generate unique IDs, persist across turns/store reloads, and support deletion."""
    fake_client = _make_fake_client(reply_text="Hampi is best visited from October to February.")
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
        client=fake_client,
    )

    create_resp = client.post("/api/chat/sessions", json={"title": "Hampi Weekend"})
    assert create_resp.status_code == 201
    created = create_resp.json()
    session_id = created["session_id"]
    owner_token = created["owner_token"]
    assert session_id
    assert owner_token

    second_resp = client.post("/api/chat/sessions", json={})
    assert second_resp.status_code == 201
    assert second_resp.json()["session_id"] != session_id

    headers = {"X-Owner-Token": owner_token}
    msg1 = client.post(
        "/api/chat/message",
        headers=headers,
        json={"session_id": session_id, "message": "When is the best time to visit Hampi?"},
    )
    assert msg1.status_code == 200
    body1 = msg1.json()
    assert body1["session_id"] == session_id
    assert body1["detected_language"] == "en"
    assert body1["message_count"] == 2
    assert body1["context_messages_used"] == 0
    assert body1["owner_token"] is None

    fake_client.models.generate_content.return_value = SimpleNamespace(
        text="You can take an overnight KSRTC Airavat bus or train to Hosapete."
    )
    msg2 = client.post(
        "/api/chat/message",
        headers=headers,
        json={"session_id": session_id, "message": "How do I reach there from Bengaluru?"},
    )
    assert msg2.status_code == 200
    body2 = msg2.json()
    assert body2["message_count"] == 4
    assert body2["context_messages_used"] == 2

    # Verify multi-turn Content structure passed on turn 2.
    call_kwargs = fake_client.models.generate_content.call_args.kwargs
    sent_contents = call_kwargs["contents"]
    assert len(sent_contents) == 3
    assert [c.role for c in sent_contents] == ["user", "model", "user"]
    assert call_kwargs["config"].max_output_tokens == 768

    # Simulate server restart by querying a brand-new ChatStore instance on the same SQLite file.
    reloaded_store = ChatStore(db_path=temp_db)
    session_record, persisted_messages = reloaded_store.get_session_history(session_id, owner_token)
    assert session_record.message_count == 4
    assert [m.role for m in persisted_messages] == ["user", "assistant", "user", "assistant"]

    history_resp = client.get(f"/api/chat/sessions/{session_id}/history", headers=headers)
    assert history_resp.status_code == 200
    assert len(history_resp.json()["messages"]) == 4

    list_resp = client.get("/api/chat/sessions", headers=headers)
    assert list_resp.status_code == 200
    assert [s["session_id"] for s in list_resp.json()["sessions"]] == [session_id]

    del_resp = client.delete(f"/api/chat/sessions/{session_id}", headers=headers)
    assert del_resp.status_code == 200
    assert del_resp.json() == {"deleted": True, "session_id": session_id}

    after_delete = client.get(f"/api/chat/sessions/{session_id}/history", headers=headers)
    assert after_delete.status_code == 404
    assert after_delete.json()["error_code"] == "SESSION_NOT_FOUND"


def test_auto_create_session_on_first_message_with_supplied_owner_token(client: TestClient) -> None:
    """Omitting session_id on POST /api/chat/message should auto-create a session and derive its title."""
    fake_client = _make_fake_client(reply_text="Try Coorg and Chikmagalur for misty hills.")
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
        client=fake_client,
    )

    resp = client.post(
        "/api/chat/message",
        headers={"X-Owner-Token": "frontend-user-token-abc"},
        json={"message": "Suggest coffee estate hill stations in Karnataka"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["session_id"]
    assert data["owner_token"] is None
    assert data["message_count"] == 2

    history = client.get(
        f"/api/chat/sessions/{data['session_id']}/history",
        headers={"X-Owner-Token": "frontend-user-token-abc"},
    )
    assert history.status_code == 200
    assert history.json()["title"].startswith("Suggest coffee estate")


def test_session_ownership_protection_blocks_other_users(client: TestClient) -> None:
    """Callers without matching X-Owner-Token must be blocked from reading, posting, or deleting."""
    fake_client = _make_fake_client(reply_text="Welcome to Mysuru!")
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
        client=fake_client,
    )

    first = client.post("/api/chat/message", json={"message": "Tell me about Mysuru Palace"})
    assert first.status_code == 200
    session_id = first.json()["session_id"]
    owner_token = first.json()["owner_token"]
    assert owner_token

    fake_client.models.generate_content.reset_mock()

    # Missing token -> 401
    no_token_hist = client.get(f"/api/chat/sessions/{session_id}/history")
    assert no_token_hist.status_code == 401
    assert no_token_hist.json()["error_code"] == "OWNER_TOKEN_REQUIRED"

    # Wrong token -> 403 and must NOT call Gemini
    wrong_headers = {"X-Owner-Token": "attacker-token"}
    assert client.get(f"/api/chat/sessions/{session_id}/history", headers=wrong_headers).status_code == 403
    wrong_post = client.post(
        "/api/chat/message",
        headers=wrong_headers,
        json={"session_id": session_id, "message": "Hijack this session"},
    )
    assert wrong_post.status_code == 403
    assert wrong_post.json()["error_code"] == "SESSION_OWNERSHIP_DENIED"
    fake_client.models.generate_content.assert_not_called()

    assert client.delete(f"/api/chat/sessions/{session_id}", headers=wrong_headers).status_code == 403

    # Original owner still succeeds
    ok_hist = client.get(
        f"/api/chat/sessions/{session_id}/history",
        headers={"X-Owner-Token": owner_token},
    )
    assert ok_hist.status_code == 200
    assert len(ok_hist.json()["messages"]) == 2


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("What are the top heritage sites near Hampi and Badami?", "en"),
        ("Namaskara! Please suggest 3 places to visit in Coorg.", "en"),
        ("ಹಂಪಿಗೆ ಹೋಗಲು ಉತ್ತಮ ಸಮಯ ಯಾವುದು?", "kn"),
        ("ಬೆಂಗಳೂರಿನಿಂದ ಮೈಸೂರಿಗೆ ರೈಲು ಸಮಯ ತಿಳಿಸಿ.", "kn"),
        ("Namaskara, Hampi ge hogbeku, yava time best?", "kn-Latn"),
        ("Namma Mysuru alli tindi elli chennagirutte?", "kn-Latn"),
        ("Bengaluru inda Gokarna ge hogoke bus sigutta?", "kn-Latn"),
    ],
)
def test_automatic_language_detection(text: str, expected: str) -> None:
    """Automatic language detector must classify English, Kannada, and Romanized Kannada accurately."""
    assert detect_language(text) == expected


def test_endpoint_passes_language_rule_and_supports_override(client: TestClient) -> None:
    """Chat endpoint should auto-detect Romanized Kannada and allow explicit language override."""
    fake_client = _make_fake_client(reply_text="Namaskara! October inda February tumba chennagirutte.")
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
        client=fake_client,
    )

    resp = client.post(
        "/api/chat/message",
        json={"message": "Namaskara, Coorg bagge swalpa maahiti kodi"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["detected_language"] == "kn-Latn"
    assert data["language_name"] == "Romanized Kannada"

    sys_instr = fake_client.models.generate_content.call_args.kwargs["config"].system_instruction
    assert "Karnataka tourism" in sys_instr
    assert "Romanized Kannada" in sys_instr

    override_resp = client.post(
        "/api/chat/message",
        headers={"X-Owner-Token": data["owner_token"]},
        json={"session_id": data["session_id"], "message": "Tell me about Coorg coffee", "language": "kn"},
    )
    assert override_resp.status_code == 200
    assert override_resp.json()["detected_language"] == "kn"


def test_context_management_trims_old_turns_and_compacts_long_replies(temp_db: Path) -> None:
    """Context window builder must enforce message and character budgets to minimize Gemini tokens."""
    messages = [
        ChatMessageRecord(
            id=idx + 1,
            session_id="s1",
            role="user" if idx % 2 == 0 else "assistant",
            content=("Very long itinerary detail. " * 45) if idx % 2 == 1 else f"Question {idx // 2 + 1} about Karnataka",
            detected_language="en",
            created_at="2026-12-11T00:00:00Z",
        )
        for idx in range(12)
    ]

    window = build_context_window(
        messages,
        "What about Gokarna beaches?",
        max_history_messages=6,
        max_context_chars=1400,
        max_assistant_chars=250,
    )

    assert window.history_messages_used <= 6
    assert window.context_chars_used <= 1400
    assert window.turns[-1].content == "What about Gokarna beaches?"
    assert window.context_summary is not None
    assert "omitted" in window.context_summary
    for turn in window.turns[:-1]:
        if turn.role == "assistant":
            assert len(turn.content) <= 250


def test_gemini_error_does_not_corrupt_history_or_leak_secret(client: TestClient, temp_db: Path) -> None:
    """Gemini failures must map cleanly to HTTP JSON errors without leaving partial turns in SQLite."""
    secret = "AIzaSySecretKeyNeverLeakPhase3"
    api_err = _make_api_error(429, "RESOURCE_EXHAUSTED", f"Quota exceeded for {secret}")
    fake_client = _make_fake_client(side_effect=api_err)
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(
        api_key=secret,
        model="gemini-3.5-flash-lite",
        client=fake_client,
    )

    resp = client.post(
        "/api/chat/message",
        headers={"X-Owner-Token": "user-123"},
        json={"message": "Plan a trip to Chikmagalur"},
    )
    assert resp.status_code == 429
    body = resp.json()
    assert body["error_code"] == "QUOTA_EXCEEDED"
    assert secret not in body["detail"]

    # No orphan session should have been saved on failure.
    store = ChatStore(db_path=temp_db)
    assert store.list_sessions("user-123") == []

    # Timeout error mapping via chat endpoint
    fake_client.models.generate_content.side_effect = httpx2.ReadTimeout("timeout")
    timeout_resp = client.post(
        "/api/chat/message",
        headers={"X-Owner-Token": "user-123"},
        json={"message": "Plan a trip to Chikmagalur"},
    )
    assert timeout_resp.status_code == 504
    assert timeout_resp.json()["error_code"] == "REQUEST_TIMEOUT"


def test_invalid_chat_inputs_return_422(client: TestClient) -> None:
    """Blank messages, blank session_id, or unsupported language values must fail validation."""
    assert client.post("/api/chat/message", json={"message": "   "}).status_code == 422
    assert client.post("/api/chat/message", json={"message": "Hi", "session_id": "   "}).status_code == 422
    assert client.post("/api/chat/message", json={"message": "Hi", "language": "fr"}).status_code == 422


def test_cors_headers_configured_for_nextjs_frontend(client: TestClient) -> None:
    """CORS must allow requests and preflight checks from the local Next.js origin."""
    preflight = client.options(
        "/api/chat/message",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type,X-Owner-Token",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert preflight.headers.get("access-control-allow-credentials") == "true"

    health = client.get("/api/health", headers={"Origin": "http://localhost:3000"})
    assert health.status_code == 200
    assert health.headers.get("access-control-allow-origin") == "http://localhost:3000"


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_GEMINI_TESTS") != "1",
    reason="Set RUN_LIVE_GEMINI_TESTS=1 to run live Gemini API connectivity tests.",
)
def test_live_gemini_chatbot_roundtrip(client: TestClient) -> None:
    """Verify real Gemini API connectivity across multi-turn chat, persistence, and history."""
    first = client.post(
        "/api/chat/message",
        json={"message": "Name two heritage sites in Hampi in one short sentence."},
    )
    assert first.status_code == 200
    body1 = first.json()
    assert body1["model"]
    assert body1["reply"]
    assert body1["detected_language"] == "en"
    assert body1["owner_token"]

    followup = client.post(
        "/api/chat/message",
        headers={"X-Owner-Token": body1["owner_token"]},
        json={"session_id": body1["session_id"], "message": "Hampige hogoke yava season best?"},
    )
    assert followup.status_code == 200
    body2 = followup.json()
    assert body2["detected_language"] == "kn-Latn"
    assert body2["context_messages_used"] == 2
    assert body2["message_count"] == 4
