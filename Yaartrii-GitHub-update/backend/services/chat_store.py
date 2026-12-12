"""SQLite-backed persistent conversation memory and session ownership store."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import sqlite3
from .database import open_database
from typing import Iterator
import uuid

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BACKEND_DIR / "data" / "yatrii_chat.db"
DEFAULT_SESSION_TITLE = "New Karnataka Trip Chat"


class ChatStoreError(Exception):
    """Base error for chat persistence and session access failures."""

    def __init__(self, message: str, *, error_code: str, status_code: int) -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.status_code = status_code


class OwnerTokenRequiredError(ChatStoreError):
    """Raised when a session-protected operation is called without an owner token."""

    def __init__(self, message: str = "X-Owner-Token header is required for this operation.") -> None:
        super().__init__(message, error_code="OWNER_TOKEN_REQUIRED", status_code=401)


class SessionOwnershipError(ChatStoreError):
    """Raised when the provided owner token does not match the session owner."""

    def __init__(self, message: str = "You do not have permission to access this conversation session.") -> None:
        super().__init__(message, error_code="SESSION_OWNERSHIP_DENIED", status_code=403)


class SessionNotFoundError(ChatStoreError):
    """Raised when a requested session ID does not exist."""

    def __init__(self, message: str = "Conversation session not found.") -> None:
        super().__init__(message, error_code="SESSION_NOT_FOUND", status_code=404)


@dataclass(frozen=True)
class ChatSessionRecord:
    """Metadata describing a persisted conversation session."""

    session_id: str
    title: str
    preferred_language: str
    created_at: str
    updated_at: str
    message_count: int = 0


@dataclass(frozen=True)
class ChatMessageRecord:
    """Single persisted message belonging to a conversation session."""

    id: int
    session_id: str
    role: str
    content: str
    detected_language: str
    created_at: str


def _utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).isoformat()


def hash_owner_token(owner_token: str) -> str:
    """Validate and hash an owner token using SHA-256 so raw secrets are never stored."""
    cleaned = (owner_token or "").strip()
    if not cleaned:
        raise OwnerTokenRequiredError()
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()


def generate_owner_token() -> str:
    """Generate a high-entropy bearer-style token for session ownership."""
    return secrets.token_urlsafe(32)


def derive_session_title(first_message: str, max_len: int = 60) -> str:
    """Create a concise single-line session title from the first user prompt."""
    collapsed = " ".join(first_message.split())
    if not collapsed:
        return DEFAULT_SESSION_TITLE
    if len(collapsed) <= max_len:
        return collapsed
    return collapsed[: max_len - 3].rstrip() + "..."


def resolve_db_path(db_path: Path | str | None = None) -> Path:
    """Resolve SQLite database path from explicit argument or CHAT_DB_PATH env var."""
    if db_path is not None:
        return Path(db_path)
    configured = (os.getenv("CHAT_DB_PATH") or "").strip()
    if configured:
        candidate = Path(configured)
        if not candidate.is_absolute():
            candidate = BACKEND_DIR.parent / candidate
        return candidate
    return DEFAULT_DB_PATH


class ChatStore:
    """Thread-safe SQLite store for chat sessions and conversation messages."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = resolve_db_path(db_path)

        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Open a SQLite connection with foreign keys enabled and automatic commit/rollback."""
        conn = open_database(self.db_path)
        try:
            conn.execute("PRAGMA foreign_keys = ON;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        """Create tables and indexes if they do not yet exist."""
        with self._connect() as conn:
            conn.executescript(
                """


                CREATE TABLE IF NOT EXISTS chat_sessions (
                    id TEXT PRIMARY KEY,
                    owner_token_hash TEXT NOT NULL,
                    title TEXT NOT NULL,
                    preferred_language TEXT NOT NULL DEFAULT 'auto',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    detected_language TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_chat_sessions_owner_updated
                    ON chat_sessions(owner_token_hash, updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_chat_messages_session_id
                    ON chat_messages(session_id, id ASC);
                """
            )

    def _get_verified_session_row(
        self,
        conn: sqlite3.Connection,
        session_id: str,
        owner_token: str | None,
    ) -> sqlite3.Row:
        """Fetch a session row and enforce ownership before returning it."""
        cleaned_id = (session_id or "").strip()
        if not cleaned_id:
            raise SessionNotFoundError()

        candidate_hash = hash_owner_token(owner_token or "")
        row = conn.execute(
            """
            SELECT id, owner_token_hash, title, preferred_language, created_at, updated_at
            FROM chat_sessions
            WHERE id = ?
            """,
            (cleaned_id,),
        ).fetchone()
        if row is None:
            raise SessionNotFoundError()

        if not hmac.compare_digest(row["owner_token_hash"], candidate_hash):
            raise SessionOwnershipError()
        return row

    def create_session(
        self,
        *,
        owner_token: str | None = None,
        title: str | None = None,
        preferred_language: str = "auto",
    ) -> tuple[ChatSessionRecord, str | None]:
        """Create a new session and return (session_record, generated_owner_token_or_none)."""
        cleaned_token = (owner_token or "").strip()
        generated_token: str | None = None
        if not cleaned_token:
            generated_token = generate_owner_token()
            cleaned_token = generated_token

        owner_hash = hash_owner_token(cleaned_token)
        session_id = str(uuid.uuid4())
        now = _utc_now_iso()
        cleaned_title = " ".join((title or "").split())[:120] or DEFAULT_SESSION_TITLE

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO chat_sessions (id, owner_token_hash, title, preferred_language, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (session_id, owner_hash, cleaned_title, preferred_language, now, now),
            )

        record = ChatSessionRecord(
            session_id=session_id,
            title=cleaned_title,
            preferred_language=preferred_language,
            created_at=now,
            updated_at=now,
            message_count=0,
        )
        return record, generated_token

    def list_sessions(self, owner_token: str | None) -> list[ChatSessionRecord]:
        """List all sessions owned by the caller ordered by most recently updated."""
        owner_hash = hash_owner_token(owner_token or "")
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    s.id,
                    s.title,
                    s.preferred_language,
                    s.created_at,
                    s.updated_at,
                    COUNT(m.id) AS message_count
                FROM chat_sessions s
                LEFT JOIN chat_messages m ON m.session_id = s.id
                WHERE s.owner_token_hash = ?
                GROUP BY s.id
                ORDER BY s.updated_at DESC
                """,
                (owner_hash,),
            ).fetchall()

        return [
            ChatSessionRecord(
                session_id=row["id"],
                title=row["title"],
                preferred_language=row["preferred_language"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                message_count=int(row["message_count"]),
            )
            for row in rows
        ]

    def get_session_history(
        self,
        session_id: str,
        owner_token: str | None,
        *,
        limit: int | None = None,
        offset: int = 0,
    ) -> tuple[ChatSessionRecord, list[ChatMessageRecord]]:
        """Verify ownership and return session metadata alongside ordered conversation messages."""
        with self._connect() as conn:
            session_row = self._get_verified_session_row(conn, session_id, owner_token)
            count_row = conn.execute(
                "SELECT COUNT(*) AS total FROM chat_messages WHERE session_id = ?",
                (session_row["id"],),
            ).fetchone()
            total_messages = int(count_row["total"]) if count_row else 0

            if limit is not None:
                msg_rows = conn.execute(
                    """
                    SELECT id, session_id, role, content, detected_language, created_at
                    FROM chat_messages
                    WHERE session_id = ?
                    ORDER BY id ASC
                    LIMIT ? OFFSET ?
                    """,
                    (session_row["id"], limit, offset),
                ).fetchall()
            else:
                msg_rows = conn.execute(
                    """
                    SELECT id, session_id, role, content, detected_language, created_at
                    FROM chat_messages
                    WHERE session_id = ?
                    ORDER BY id ASC
                    """,
                    (session_row["id"],),
                ).fetchall()

        session_record = ChatSessionRecord(
            session_id=session_row["id"],
            title=session_row["title"],
            preferred_language=session_row["preferred_language"],
            created_at=session_row["created_at"],
            updated_at=session_row["updated_at"],
            message_count=total_messages,
        )
        messages = [
            ChatMessageRecord(
                id=int(row["id"]),
                session_id=row["session_id"],
                role=row["role"],
                content=row["content"],
                detected_language=row["detected_language"],
                created_at=row["created_at"],
            )
            for row in msg_rows
        ]
        return session_record, messages

    def append_turn(
        self,
        *,
        session_id: str,
        owner_token: str | None,
        user_message: str,
        assistant_message: str,
        detected_language: str,
    ) -> int:
        """Persist a completed user + assistant turn atomically and return updated message count."""
        now = _utc_now_iso()
        with self._connect() as conn:
            session_row = self._get_verified_session_row(conn, session_id, owner_token)
            conn.execute(
                """
                INSERT INTO chat_messages (session_id, role, content, detected_language, created_at)
                VALUES (?, 'user', ?, ?, ?)
                """,
                (session_row["id"], user_message, detected_language, now),
            )
            conn.execute(
                """
                INSERT INTO chat_messages (session_id, role, content, detected_language, created_at)
                VALUES (?, 'assistant', ?, ?, ?)
                """,
                (session_row["id"], assistant_message, detected_language, now),
            )

            next_title = session_row["title"]
            if next_title == DEFAULT_SESSION_TITLE:
                next_title = derive_session_title(user_message)

            conn.execute(
                """
                UPDATE chat_sessions
                SET title = ?, updated_at = ?
                WHERE id = ?
                """,
                (next_title, now, session_row["id"]),
            )
            count_row = conn.execute(
                "SELECT COUNT(*) AS total FROM chat_messages WHERE session_id = ?",
                (session_row["id"],),
            ).fetchone()
            return int(count_row["total"]) if count_row else 0

    def delete_session(self, session_id: str, owner_token: str | None) -> None:
        """Verify ownership and delete a session along with all of its messages."""
        with self._connect() as conn:
            session_row = self._get_verified_session_row(conn, session_id, owner_token)
            conn.execute("DELETE FROM chat_sessions WHERE id = ?", (session_row["id"],))

