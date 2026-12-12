"""SQLite-backed persistence, revision history, and ownership protection for Phase 4 itineraries."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import hmac
import json
import os
from pathlib import Path
import sqlite3
from .database import open_database
from typing import Iterator
import uuid

try:
    from backend.services.chat_store import (
        BACKEND_DIR,
        ChatStoreError,
        generate_owner_token,
        hash_owner_token,
        resolve_db_path,
    )
    from backend.services.itinerary_schemas import (
        GeneratedItinerary,
        ItineraryGenerateRequest,
        ItineraryRevisionItem,
        ItinerarySummaryResponse,
        RevisionAction,
    )
except ModuleNotFoundError:
    from services.chat_store import (
        BACKEND_DIR,
        ChatStoreError,
        generate_owner_token,
        hash_owner_token,
        resolve_db_path,
    )
    from services.itinerary_schemas import (
        GeneratedItinerary,
        ItineraryGenerateRequest,
        ItineraryRevisionItem,
        ItinerarySummaryResponse,
        RevisionAction,
    )

ITINERARY_SCHEMA_VERSION = 1


class ItineraryNotFoundError(ChatStoreError):
    """Raised when a requested itinerary ID does not exist."""

    def __init__(self, message: str = "Itinerary not found.") -> None:
        super().__init__(message, error_code="ITINERARY_NOT_FOUND", status_code=404)


class ItineraryOwnershipError(ChatStoreError):
    """Raised when the provided owner token does not match the itinerary owner."""

    def __init__(self, message: str = "You do not have permission to access this itinerary.") -> None:
        super().__init__(message, error_code="ITINERARY_OWNERSHIP_DENIED", status_code=403)


@dataclass(frozen=True)
class StoredItineraryRecord:
    """Hydrated itinerary record with preferences, structured itinerary, and revisions."""

    itinerary_id: str
    current_revision: int
    detected_language: str
    language_name: str
    model: str
    preferences: ItineraryGenerateRequest
    itinerary: GeneratedItinerary
    revisions: list[ItineraryRevisionItem]
    created_at: str
    updated_at: str


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def resolve_itinerary_db_path(db_path: Path | str | None = None) -> Path:
    """Resolve SQLite path, preferring explicit arg, ITINERARY_DB_PATH, or shared CHAT_DB_PATH."""
    if db_path is not None:
        return Path(db_path)
    configured = (os.getenv("ITINERARY_DB_PATH") or "").strip()
    if configured:
        candidate = Path(configured)
        if not candidate.is_absolute():
            candidate = BACKEND_DIR.parent / candidate
        return candidate
    return resolve_db_path(None)


class ItineraryStore:
    """Thread-safe SQLite store for personalized itineraries and revision history."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = resolve_itinerary_db_path(db_path)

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
        """Create itinerary tables non-destructively alongside existing chatbot tables."""
        with self._connect() as conn:
            conn.executescript(
                """


                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS itineraries (
                    id TEXT PRIMARY KEY,
                    owner_token_hash TEXT NOT NULL,
                    trip_title TEXT NOT NULL,
                    starting_location TEXT NOT NULL,
                    destinations_json TEXT NOT NULL,
                    preferences_json TEXT NOT NULL,
                    itinerary_json TEXT NOT NULL,
                    detected_language TEXT NOT NULL,
                    language_name TEXT NOT NULL,
                    model TEXT NOT NULL,
                    current_revision INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS itinerary_revisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    itinerary_id TEXT NOT NULL,
                    revision_number INTEGER NOT NULL,
                    action TEXT NOT NULL CHECK (action IN ('generate', 'regenerate', 'customize')),
                    instruction TEXT,
                    preferences_json TEXT NOT NULL,
                    itinerary_json TEXT NOT NULL,
                    detected_language TEXT NOT NULL,
                    model TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (itinerary_id) REFERENCES itineraries(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_itineraries_owner_updated
                    ON itineraries(owner_token_hash, updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_itinerary_revisions_itinerary_rev
                    ON itinerary_revisions(itinerary_id, revision_number ASC);
                """
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO schema_migrations (version, name, applied_at)
                VALUES (?, ?, ?)
                """,
                (ITINERARY_SCHEMA_VERSION, "phase4_itineraries_and_revisions", _utc_now_iso()),
            )

    def _get_verified_itinerary_row(
        self,
        conn: sqlite3.Connection,
        itinerary_id: str,
        owner_token: str | None,
    ) -> sqlite3.Row:
        """Fetch an itinerary row and enforce ownership before returning it."""
        cleaned_id = (itinerary_id or "").strip()
        if not cleaned_id:
            raise ItineraryNotFoundError()

        candidate_hash = hash_owner_token(owner_token or "")
        row = conn.execute(
            """
            SELECT *
            FROM itineraries
            WHERE id = ?
            """,
            (cleaned_id,),
        ).fetchone()
        if row is None:
            raise ItineraryNotFoundError()

        if not hmac.compare_digest(row["owner_token_hash"], candidate_hash):
            raise ItineraryOwnershipError()
        return row

    def _load_revisions(self, conn: sqlite3.Connection, itinerary_id: str) -> list[ItineraryRevisionItem]:
        rows = conn.execute(
            """
            SELECT revision_number, action, instruction, detected_language, model, created_at
            FROM itinerary_revisions
            WHERE itinerary_id = ?
            ORDER BY revision_number ASC
            """,
            (itinerary_id,),
        ).fetchall()
        return [
            ItineraryRevisionItem(
                revision_number=int(row["revision_number"]),
                action=row["action"],
                instruction=row["instruction"],
                detected_language=row["detected_language"],
                model=row["model"],
                created_at=row["created_at"],
            )
            for row in rows
        ]

    @staticmethod
    def _hydrate_record(
        row: sqlite3.Row,
        revisions: list[ItineraryRevisionItem],
    ) -> StoredItineraryRecord:
        preferences = ItineraryGenerateRequest.model_validate_json(row["preferences_json"])
        itinerary = GeneratedItinerary.model_validate_json(row["itinerary_json"])
        return StoredItineraryRecord(
            itinerary_id=row["id"],
            current_revision=int(row["current_revision"]),
            detected_language=row["detected_language"],
            language_name=row["language_name"],
            model=row["model"],
            preferences=preferences,
            itinerary=itinerary,
            revisions=revisions,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create_itinerary(
        self,
        *,
        owner_token: str | None,
        preferences: ItineraryGenerateRequest,
        itinerary: GeneratedItinerary,
        detected_language: str,
        language_name: str,
        model: str,
    ) -> tuple[StoredItineraryRecord, str | None]:
        """Persist a newly generated itinerary and its initial revision."""
        cleaned_token = (owner_token or "").strip()
        generated_token: str | None = None
        if not cleaned_token:
            generated_token = generate_owner_token()
            cleaned_token = generated_token

        owner_hash = hash_owner_token(cleaned_token)
        itinerary_id = str(uuid.uuid4())
        now = _utc_now_iso()
        prefs_json = preferences.model_dump_json()
        itinerary_json = itinerary.model_dump_json()
        destinations_json = json.dumps(itinerary.destinations, ensure_ascii=False)

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO itineraries (
                    id, owner_token_hash, trip_title, starting_location, destinations_json,
                    preferences_json, itinerary_json, detected_language, language_name,
                    model, current_revision, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    itinerary_id,
                    owner_hash,
                    itinerary.trip_title,
                    itinerary.starting_location,
                    destinations_json,
                    prefs_json,
                    itinerary_json,
                    detected_language,
                    language_name,
                    model,
                    now,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO itinerary_revisions (
                    itinerary_id, revision_number, action, instruction,
                    preferences_json, itinerary_json, detected_language, model, created_at
                )
                VALUES (?, 1, 'generate', ?, ?, ?, ?, ?, ?)
                """,
                (
                    itinerary_id,
                    preferences.custom_instructions,
                    prefs_json,
                    itinerary_json,
                    detected_language,
                    model,
                    now,
                ),
            )
            row = self._get_verified_itinerary_row(conn, itinerary_id, cleaned_token)
            revisions = self._load_revisions(conn, itinerary_id)

        return self._hydrate_record(row, revisions), generated_token

    def get_itinerary(self, itinerary_id: str, owner_token: str | None) -> StoredItineraryRecord:
        """Verify ownership and retrieve an itinerary along with its revision audit list."""
        with self._connect() as conn:
            row = self._get_verified_itinerary_row(conn, itinerary_id, owner_token)
            revisions = self._load_revisions(conn, row["id"])
        return self._hydrate_record(row, revisions)

    def list_itineraries(self, owner_token: str | None) -> list[ItinerarySummaryResponse]:
        """List saved itineraries owned by the caller ordered by most recently updated."""
        owner_hash = hash_owner_token(owner_token or "")
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, trip_title, starting_location, destinations_json, itinerary_json,
                       detected_language, language_name, current_revision, created_at, updated_at
                FROM itineraries
                WHERE owner_token_hash = ?
                ORDER BY updated_at DESC
                """,
                (owner_hash,),
            ).fetchall()

        summaries: list[ItinerarySummaryResponse] = []
        for row in rows:
            itinerary_data = json.loads(row["itinerary_json"])
            budget_data = itinerary_data.get("budget_summary", {})
            summaries.append(
                ItinerarySummaryResponse(
                    itinerary_id=row["id"],
                    trip_title=row["trip_title"],
                    starting_location=row["starting_location"],
                    destinations=json.loads(row["destinations_json"]),
                    start_date=str(itinerary_data.get("start_date", "")),
                    end_date=str(itinerary_data.get("end_date", "")),
                    num_days=int(itinerary_data.get("num_days", 1)),
                    target_budget_inr=float(budget_data.get("target_budget_inr", 0.0)),
                    estimated_total_inr=float(budget_data.get("estimated_total_inr", 0.0)),
                    detected_language=row["detected_language"],
                    language_name=row["language_name"],
                    current_revision=int(row["current_revision"]),
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                )
            )
        return summaries

    def save_revision(
        self,
        *,
        itinerary_id: str,
        owner_token: str | None,
        action: RevisionAction,
        instruction: str | None,
        preferences: ItineraryGenerateRequest,
        itinerary: GeneratedItinerary,
        detected_language: str,
        language_name: str,
        model: str,
    ) -> StoredItineraryRecord:
        """Verify ownership, increment revision, and persist an updated itinerary atomically."""
        now = _utc_now_iso()
        prefs_json = preferences.model_dump_json()
        itinerary_json = itinerary.model_dump_json()
        destinations_json = json.dumps(itinerary.destinations, ensure_ascii=False)

        with self._connect() as conn:
            existing = self._get_verified_itinerary_row(conn, itinerary_id, owner_token)
            next_revision = int(existing["current_revision"]) + 1

            conn.execute(
                """
                UPDATE itineraries
                SET trip_title = ?, starting_location = ?, destinations_json = ?,
                    preferences_json = ?, itinerary_json = ?, detected_language = ?,
                    language_name = ?, model = ?, current_revision = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    itinerary.trip_title,
                    itinerary.starting_location,
                    destinations_json,
                    prefs_json,
                    itinerary_json,
                    detected_language,
                    language_name,
                    model,
                    next_revision,
                    now,
                    existing["id"],
                ),
            )
            conn.execute(
                """
                INSERT INTO itinerary_revisions (
                    itinerary_id, revision_number, action, instruction,
                    preferences_json, itinerary_json, detected_language, model, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    existing["id"],
                    next_revision,
                    action,
                    instruction,
                    prefs_json,
                    itinerary_json,
                    detected_language,
                    model,
                    now,
                ),
            )
            updated_row = self._get_verified_itinerary_row(conn, existing["id"], owner_token)
            revisions = self._load_revisions(conn, existing["id"])

        return self._hydrate_record(updated_row, revisions)

    def delete_itinerary(self, itinerary_id: str, owner_token: str | None) -> None:
        """Verify ownership and permanently delete an itinerary and all its revisions."""
        with self._connect() as conn:
            row = self._get_verified_itinerary_row(conn, itinerary_id, owner_token)
            conn.execute("DELETE FROM itineraries WHERE id = ?", (row["id"],))

