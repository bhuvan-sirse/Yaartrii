"""Reusable Google Gemini AI service for Yatrii AI.

Centralizes Gemini SDK setup, configuration loading, text generation,
and safe error mapping so future features (chatbot, trip planner,
Kannada-English translator) can share one reliable interface.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
import os
from pathlib import Path
import time
from typing import Any, Sequence

from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
import httpx
import httpx2

logger = logging.getLogger("yatrii.gemini")

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_ENV_PATH = BACKEND_DIR / ".env"
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_TIMEOUT_MS = 30_000
DEFAULT_MAX_RETRIES = 2
DEFAULT_RETRY_BACKOFF_SECONDS = 0.35
PLACEHOLDER_API_KEYS = {"", "your_gemini_api_key_here"}


class GeminiServiceError(Exception):
    """Base exception for all Gemini service failures."""

    def __init__(self, message: str, *, error_code: str, status_code: int) -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.status_code = status_code


class GeminiAuthError(GeminiServiceError):
    """Raised when the Gemini API key is missing, placeholder, or rejected."""

    def __init__(self, message: str = "Gemini API key is missing or invalid.") -> None:
        super().__init__(message, error_code="INVALID_API_KEY", status_code=401)


class GeminiModelUnavailableError(GeminiServiceError):
    """Raised when the configured Gemini model does not exist or is temporarily unavailable."""

    def __init__(self, message: str = "Configured Gemini model is currently unavailable.") -> None:
        super().__init__(message, error_code="MODEL_UNAVAILABLE", status_code=503)


class GeminiQuotaExceededError(GeminiServiceError):
    """Raised when the Gemini API quota or rate limit has been exceeded."""

    def __init__(self, message: str = "Gemini API quota or rate limit exceeded. Please try again later.") -> None:
        super().__init__(message, error_code="QUOTA_EXCEEDED", status_code=429)


class GeminiTimeoutError(GeminiServiceError):
    """Raised when a Gemini API request times out."""

    def __init__(self, message: str = "Gemini API request timed out. Please try again.") -> None:
        super().__init__(message, error_code="REQUEST_TIMEOUT", status_code=504)


class GeminiConnectionError(GeminiServiceError):
    """Raised when the backend cannot reach the Gemini API due to network/DNS failure."""

    def __init__(self, message: str = "Unable to connect to the Gemini API. Check your internet connection.") -> None:
        super().__init__(message, error_code="CONNECTION_ERROR", status_code=503)


class GeminiUpstreamError(GeminiServiceError):
    """Raised for unexpected upstream API errors or empty model responses."""

    def __init__(self, message: str = "Gemini API returned an unexpected error.") -> None:
        super().__init__(message, error_code="UPSTREAM_ERROR", status_code=502)


@dataclass(frozen=True)
class GeminiGenerationResult:
    """Structured result returned by Gemini text generation."""

    reply: str
    model: str


@dataclass(frozen=True)
class GeminiChatTurn:
    """Single conversation turn passed to Gemini multi-turn generation."""

    role: str
    content: str


def _sanitize_secret(text: str, secret: str | None) -> str:
    """Redact the API key if an upstream exception string accidentally includes it."""
    if secret and secret in text:
        return text.replace(secret, "[REDACTED]")
    return text


def load_gemini_settings(env_path: Path | None = None) -> tuple[str, str]:
    """Load GEMINI_API_KEY and GEMINI_MODEL from .env / environment variables."""
    target_env = env_path or DEFAULT_ENV_PATH
    if target_env.exists():
        load_dotenv(target_env, override=False)

    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    model = (os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    return api_key, model


class GeminiService:
    """Reusable client wrapper around the official google-genai SDK."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        timeout_ms: int = DEFAULT_TIMEOUT_MS,
        max_retries: int | None = None,
        retry_backoff_seconds: float | None = None,
        client: Any | None = None,
        env_path: Path | None = None,
    ) -> None:
        loaded_key, loaded_model = load_gemini_settings(env_path)
        self._api_key = loaded_key if api_key is None else api_key.strip()
        self.model = loaded_model if model is None else model.strip()
        self.timeout_ms = timeout_ms
        self.max_retries = self._resolve_max_retries(max_retries)
        self.retry_backoff_seconds = self._resolve_backoff(retry_backoff_seconds)
        self._client = client

    @staticmethod
    def _resolve_max_retries(explicit: int | None) -> int:
        if explicit is not None:
            return max(0, min(explicit, 5))
        raw = (os.getenv("GEMINI_MAX_RETRIES") or "").strip()
        if raw:
            try:
                return max(0, min(int(raw), 5))
            except ValueError:
                pass
        return DEFAULT_MAX_RETRIES

    @staticmethod
    def _resolve_backoff(explicit: float | None) -> float:
        if explicit is not None:
            return max(0.0, min(explicit, 5.0))
        raw = (os.getenv("GEMINI_RETRY_BACKOFF_SECONDS") or "").strip()
        if raw:
            try:
                return max(0.0, min(float(raw), 5.0))
            except ValueError:
                pass
        return DEFAULT_RETRY_BACKOFF_SECONDS

    def _get_client(self) -> Any:
        """Validate configuration and return a cached google-genai Client instance."""
        if self._client is not None:
            return self._client

        if self._api_key in PLACEHOLDER_API_KEYS:
            raise GeminiAuthError(
                "GEMINI_API_KEY is not configured. Set a valid key in backend/.env."
            )

        self._client = genai.Client(
            api_key=self._api_key,
            http_options=genai_types.HttpOptions(timeout=self.timeout_ms),
        )
        return self._client

    def _build_config(
        self,
        *,
        system_instruction: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
        response_mime_type: str | None = None,
        response_schema: Any | None = None,
    ) -> genai_types.GenerateContentConfig | None:
        """Build a GenerateContentConfig only when optional generation parameters are set."""
        config_kwargs: dict[str, Any] = {}
        if system_instruction:
            config_kwargs["system_instruction"] = system_instruction
        if temperature is not None:
            config_kwargs["temperature"] = temperature
        if max_output_tokens is not None:
            config_kwargs["max_output_tokens"] = max_output_tokens
        if response_mime_type:
            config_kwargs["response_mime_type"] = response_mime_type
        if response_schema is not None:
            config_kwargs["response_schema"] = response_schema
        return genai_types.GenerateContentConfig(**config_kwargs) if config_kwargs else None

    @staticmethod
    def _is_transient_api_error(exc: Exception) -> bool:
        """Return True only for transient upstream capacity/internal errors worth retrying."""
        if not isinstance(exc, genai_errors.APIError):
            return False
        code = getattr(exc, "code", None)
        status = str(getattr(exc, "status", "") or "").upper()
        return code in (500, 503) or status in ("UNAVAILABLE", "INTERNAL")

    def _execute_generation(
        self,
        *,
        contents: Any,
        system_instruction: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
        response_mime_type: str | None = None,
        response_schema: Any | None = None,
    ) -> GeminiGenerationResult:
        """Invoke google-genai generate_content with bounded retries for transient 503s and shared error mapping."""
        target_model = (model or self.model).strip()
        client = self._get_client()
        config = self._build_config(
            system_instruction=system_instruction,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            response_mime_type=response_mime_type,
            response_schema=response_schema,
        )

        response: Any = None
        for attempt in range(self.max_retries + 1):
            try:
                response = client.models.generate_content(
                    model=target_model,
                    contents=contents,
                    config=config,
                )
                break
            except Exception as exc:
                if attempt < self.max_retries and self._is_transient_api_error(exc):
                    delay = self.retry_backoff_seconds * (2**attempt)
                    logger.warning(
                        "Transient Gemini error (model=%s, attempt=%d/%d); retrying in %.2fs",
                        target_model,
                        attempt + 1,
                        self.max_retries + 1,
                        delay,
                    )
                    if delay > 0:
                        time.sleep(delay)
                    continue
                raise self._map_exception(exc, target_model) from exc

        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise GeminiUpstreamError(
                f"Gemini model '{target_model}' returned an empty response."
            )

        return GeminiGenerationResult(reply=text, model=target_model)

    def generate_text(
        self,
        prompt: str,
        *,
        system_instruction: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
        response_mime_type: str | None = None,
        response_schema: Any | None = None,
    ) -> GeminiGenerationResult:
        """Generate text or structured JSON from Gemini for any feature."""
        cleaned_prompt = prompt.strip()
        if not cleaned_prompt:
            raise ValueError("Prompt must not be empty.")

        return self._execute_generation(
            contents=cleaned_prompt,
            system_instruction=system_instruction,
            model=model,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            response_mime_type=response_mime_type,
            response_schema=response_schema,
        )

    def generate_structured_json(
        self,
        prompt: str,
        *,
        response_schema: Any,
        system_instruction: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> GeminiGenerationResult:
        """Generate schema-constrained JSON output from Gemini."""
        return self.generate_text(
            prompt,
            system_instruction=system_instruction,
            model=model,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            response_mime_type="application/json",
            response_schema=response_schema,
        )

    def generate_chat_reply(
        self,
        turns: Sequence[GeminiChatTurn],
        *,
        system_instruction: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> GeminiGenerationResult:
        """Generate a multi-turn chat reply reusing the configured Gemini client and model."""
        contents: list[genai_types.Content] = []
        for turn in turns:
            cleaned = turn.content.strip()
            if not cleaned:
                continue
            gemini_role = "model" if turn.role in ("assistant", "model") else "user"
            contents.append(
                genai_types.Content(
                    role=gemini_role,
                    parts=[genai_types.Part.from_text(text=cleaned)],
                )
            )

        if not contents:
            raise ValueError("Chat turns must contain at least one non-empty message.")

        return self._execute_generation(
            contents=contents,
            system_instruction=system_instruction,
            model=model,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )

    def _map_exception(self, exc: Exception, model: str) -> GeminiServiceError:
        """Translate SDK, HTTP, and network exceptions into safe, user-facing service errors."""
        if isinstance(exc, GeminiServiceError):
            return exc

        raw_detail = _sanitize_secret(str(exc), self._api_key)
        lower_detail = raw_detail.lower()

        if isinstance(exc, (TimeoutError, httpx.TimeoutException, httpx2.TimeoutException)):
            logger.warning("Gemini request timed out (model=%s)", model)
            return GeminiTimeoutError()

        if isinstance(
            exc,
            (
                ConnectionError,
                httpx.ConnectError,
                httpx.NetworkError,
                httpx2.ConnectError,
                httpx2.NetworkError,
            ),
        ):
            logger.warning("Gemini network connection error (model=%s): %s", model, type(exc).__name__)
            return GeminiConnectionError()

        if isinstance(exc, genai_errors.APIError):
            code = getattr(exc, "code", None)
            status = str(getattr(exc, "status", "") or "").upper()

            if (
                code in (401, 403)
                or status in ("UNAUTHENTICATED", "PERMISSION_DENIED")
                or "api key" in lower_detail
                or "api_key_invalid" in lower_detail
            ):
                logger.warning("Gemini authentication failure (status=%s)", code or status)
                return GeminiAuthError("Gemini API key was rejected or lacks permission.")

            if code == 429 or status == "RESOURCE_EXHAUSTED" or "quota" in lower_detail:
                logger.warning("Gemini quota exceeded (model=%s)", model)
                return GeminiQuotaExceededError()

            if code == 404 or status == "NOT_FOUND":
                logger.warning("Gemini model not found (model=%s, code=%s)", model, code)
                return GeminiModelUnavailableError(
                    f"Gemini model '{model}' was not found or is not supported for this project."
                )

            if code == 503 or status == "UNAVAILABLE":
                logger.warning("Gemini model temporarily overloaded (model=%s, code=%s)", model, code)
                return GeminiModelUnavailableError(
                    f"Gemini model '{model}' is temporarily experiencing high demand. Please try again shortly."
                )

            if code in (408, 504) or status == "DEADLINE_EXCEEDED":
                logger.warning("Gemini upstream timeout (model=%s, code=%s)", model, code)
                return GeminiTimeoutError()

            logger.warning("Gemini APIError (model=%s, code=%s, status=%s)", model, code, status)
            return GeminiUpstreamError(
                f"Gemini API error ({code or status or 'unknown'}). Please try again later."
            )

        if isinstance(exc, OSError):
            logger.warning("OS network error calling Gemini (model=%s): %s", model, type(exc).__name__)
            return GeminiConnectionError()

        logger.warning("Unexpected Gemini failure (model=%s): %s", model, type(exc).__name__)
        return GeminiUpstreamError()


def get_gemini_service() -> GeminiService:
    """FastAPI dependency provider returning a GeminiService configured from backend/.env."""
    return GeminiService()
