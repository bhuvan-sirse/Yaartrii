"""Orchestrates Karnataka tourism chat, language detection, context windowing, and persistence."""

from __future__ import annotations

from dataclasses import dataclass
import os
from typing import Sequence

try:
    from backend.services.chat_store import ChatMessageRecord, ChatStore
    from backend.services.gemini_service import GeminiChatTurn, GeminiService
    from backend.services.language_service import LanguageInput, resolve_language
    from backend.services.tourism_prompt import build_chat_system_instruction
except ModuleNotFoundError:
    from services.chat_store import ChatMessageRecord, ChatStore
    from services.gemini_service import GeminiChatTurn, GeminiService
    from services.language_service import LanguageInput, resolve_language
    from services.tourism_prompt import build_chat_system_instruction

DEFAULT_MAX_HISTORY_MESSAGES = 10
DEFAULT_MAX_CONTEXT_CHARS = 6000
DEFAULT_HISTORICAL_ASSISTANT_MAX_CHARS = 700
DEFAULT_MAX_OUTPUT_TOKENS = 768


def _read_positive_int_env(name: str, default: int, *, minimum: int = 1) -> int:
    """Parse an integer environment variable safely with a lower bound."""
    raw = (os.getenv(name) or "").strip()
    if not raw:
        return default
    try:
        parsed = int(raw)
    except ValueError:
        return default
    return max(parsed, minimum)


@dataclass(frozen=True)
class ContextWindowResult:
    """Bounded conversation turns and metadata sent to Gemini."""

    turns: list[GeminiChatTurn]
    context_summary: str | None
    history_messages_used: int
    context_chars_used: int


@dataclass(frozen=True)
class ChatReplyResult:
    """Complete result returned by the Karnataka tourism chat service."""

    session_id: str
    reply: str
    detected_language: str
    language_name: str
    model: str
    message_count: int
    context_messages_used: int
    owner_token: str | None = None


def compact_history_text(text: str, role: str, max_assistant_chars: int) -> str:
    """Trim overly long historical assistant replies to reduce repeat token usage."""
    cleaned = " ".join(text.split())
    if role == "assistant" and len(cleaned) > max_assistant_chars:
        return cleaned[: max_assistant_chars - 3].rstrip() + "..."
    return cleaned


def build_context_window(
    stored_messages: Sequence[ChatMessageRecord],
    new_user_message: str,
    *,
    max_history_messages: int = DEFAULT_MAX_HISTORY_MESSAGES,
    max_context_chars: int = DEFAULT_MAX_CONTEXT_CHARS,
    max_assistant_chars: int = DEFAULT_HISTORICAL_ASSISTANT_MAX_CHARS,
) -> ContextWindowResult:
    """Select a bounded recent window of messages within a strict character/token budget."""
    cleaned_current = new_user_message.strip()
    if not stored_messages or max_history_messages <= 0:
        return ContextWindowResult(
            turns=[GeminiChatTurn(role="user", content=cleaned_current)],
            context_summary=None,
            history_messages_used=0,
            context_chars_used=len(cleaned_current),
        )

    candidate_history = list(stored_messages[-max_history_messages:])
    remaining_budget = max(max_context_chars - len(cleaned_current), 0)

    selected_reversed: list[GeminiChatTurn] = []
    used_chars = len(cleaned_current)

    for record in reversed(candidate_history):
        compacted = compact_history_text(record.content, record.role, max_assistant_chars)
        if not compacted:
            continue
        if len(compacted) > remaining_budget:
            break
        selected_reversed.append(GeminiChatTurn(role=record.role, content=compacted))
        remaining_budget -= len(compacted)
        used_chars += len(compacted)

    selected_history = list(reversed(selected_reversed))
    omitted_count = len(stored_messages) - len(selected_history)

    context_summary: str | None = None
    if omitted_count > 0:
        first_user = next((m.content for m in stored_messages if m.role == "user"), "")
        topic_snippet = " ".join(first_user.split())[:140]
        if topic_snippet:
            context_summary = (
                f"Earlier topic: {topic_snippet} "
                f"({omitted_count} older messages omitted to conserve context)."
            )
        else:
            context_summary = f"{omitted_count} older messages omitted to conserve context."

    turns = [*selected_history, GeminiChatTurn(role="user", content=cleaned_current)]
    return ContextWindowResult(
        turns=turns,
        context_summary=context_summary,
        history_messages_used=len(selected_history),
        context_chars_used=used_chars,
    )


class TourismChatService:
    """High-level chatbot service combining SQLite memory, language detection, and Gemini."""

    def __init__(
        self,
        *,
        store: ChatStore,
        gemini_service: GeminiService,
        max_history_messages: int | None = None,
        max_context_chars: int | None = None,
        max_output_tokens: int | None = None,
    ) -> None:
        self.store = store
        self.gemini_service = gemini_service
        self.max_history_messages = (
            max_history_messages
            if max_history_messages is not None
            else _read_positive_int_env("CHAT_MAX_HISTORY_MESSAGES", DEFAULT_MAX_HISTORY_MESSAGES, minimum=0)
        )
        self.max_context_chars = (
            max_context_chars
            if max_context_chars is not None
            else _read_positive_int_env("CHAT_MAX_CONTEXT_CHARS", DEFAULT_MAX_CONTEXT_CHARS, minimum=500)
        )
        self.max_output_tokens = (
            max_output_tokens
            if max_output_tokens is not None
            else _read_positive_int_env("GEMINI_MAX_OUTPUT_TOKENS", DEFAULT_MAX_OUTPUT_TOKENS, minimum=64)
        )

    def send_message(
        self,
        *,
        message: str,
        session_id: str | None = None,
        owner_token: str | None = None,
        language: LanguageInput = "auto",
    ) -> ChatReplyResult:
        """Process a user chat message with ownership verification, language detection, and persistence."""
        cleaned_message = message.strip()
        if not cleaned_message:
            raise ValueError("Message must not be empty.")

        existing_history: list[ChatMessageRecord] = []
        target_session_id = (session_id or "").strip() or None

        # Verify session ownership BEFORE calling Gemini so unauthorized requests never spend quota.
        if target_session_id is not None:
            _, existing_history = self.store.get_session_history(target_session_id, owner_token)

        lang_result = resolve_language(cleaned_message, preferred=language)
        window = build_context_window(
            existing_history,
            cleaned_message,
            max_history_messages=self.max_history_messages,
            max_context_chars=self.max_context_chars,
        )
        system_instruction = build_chat_system_instruction(
            lang_result.code,
            context_summary=window.context_summary,
        )

        gemini_result = self.gemini_service.generate_chat_reply(
            window.turns,
            system_instruction=system_instruction,
            temperature=0.4,
            max_output_tokens=self.max_output_tokens,
        )

        generated_owner_token: str | None = None
        effective_owner_token = owner_token
        if target_session_id is None:
            session_record, generated_owner_token = self.store.create_session(
                owner_token=owner_token,
                preferred_language=language,
            )
            target_session_id = session_record.session_id
            if generated_owner_token is not None:
                effective_owner_token = generated_owner_token

        message_count = self.store.append_turn(
            session_id=target_session_id,
            owner_token=effective_owner_token,
            user_message=cleaned_message,
            assistant_message=gemini_result.reply,
            detected_language=lang_result.code,
        )

        return ChatReplyResult(
            session_id=target_session_id,
            reply=gemini_result.reply,
            detected_language=lang_result.code,
            language_name=lang_result.name,
            model=gemini_result.model,
            message_count=message_count,
            context_messages_used=window.history_messages_used,
            owner_token=generated_owner_token,
        )
