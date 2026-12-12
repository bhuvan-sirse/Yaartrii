"""Orchestrates personalized Karnataka itinerary generation, customization, validation, and persistence."""

from __future__ import annotations

from datetime import timedelta
import json
import os
import re

from pydantic import ValidationError

try:
    from backend.services.gemini_service import GeminiService, GeminiUpstreamError
    from backend.services.itinerary_prompt import (
        build_customization_prompt,
        build_generation_prompt,
        build_itinerary_system_instruction,
    )
    from backend.services.itinerary_schemas import (
        BudgetSummary,
        ExpenseBreakdown,
        GeneratedItinerary,
        ItineraryCustomizeRequest,
        ItineraryGenerateRequest,
        ItineraryRegenerateRequest,
        ItineraryResponse,
    )
    from backend.services.itinerary_store import ItineraryStore, StoredItineraryRecord
    from backend.services.language_service import LanguageInput, resolve_language
except ModuleNotFoundError:
    from services.gemini_service import GeminiService, GeminiUpstreamError
    from services.itinerary_prompt import (
        build_customization_prompt,
        build_generation_prompt,
        build_itinerary_system_instruction,
    )
    from services.itinerary_schemas import (
        BudgetSummary,
        ExpenseBreakdown,
        GeneratedItinerary,
        ItineraryCustomizeRequest,
        ItineraryGenerateRequest,
        ItineraryRegenerateRequest,
        ItineraryResponse,
    )
    from services.itinerary_store import ItineraryStore, StoredItineraryRecord
    from services.language_service import LanguageInput, resolve_language

DEFAULT_ITINERARY_MAX_OUTPUT_TOKENS = 4096

DEFAULT_BUDGET_DISCLAIMER = (
    "All prices, entry fees, durations, and travel times are approximate estimates for planning only "
    "and are not live-verified."
)
DEFAULT_ACCURACY_DISCLAIMER = (
    "Estimated itinerary only: hotel availability, live ticket prices, current opening hours, live maps, "
    "and real-time bus/train schedules are not connected. Verify details with official operators before booking."
)

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _read_max_output_tokens() -> int:
    raw = (os.getenv("GEMINI_ITINERARY_MAX_OUTPUT_TOKENS") or "").strip()
    if raw:
        try:
            return max(512, int(raw))
        except ValueError:
            pass
    return DEFAULT_ITINERARY_MAX_OUTPUT_TOKENS


def _strip_json_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = _CODE_FENCE_RE.sub("", cleaned).strip()
    return cleaned


def parse_and_validate_itinerary(
    raw_text: str,
    *,
    preferences: ItineraryGenerateRequest,
    enforce_exact_days: bool,
) -> GeneratedItinerary:
    """Parse structured JSON from Gemini, validate schema, and reconcile budget math."""
    cleaned_json = _strip_json_fences(raw_text)
    try:
        parsed_dict = json.loads(cleaned_json)
    except json.JSONDecodeError as exc:
        raise GeminiUpstreamError(
            "Gemini returned invalid JSON for the itinerary. Please try again."
        ) from exc

    if not isinstance(parsed_dict, dict):
        raise GeminiUpstreamError("Gemini returned an unexpected itinerary payload format.")

    try:
        itinerary = GeneratedItinerary.model_validate(parsed_dict)
    except ValidationError as exc:
        raise GeminiUpstreamError(
            "Gemini returned an incomplete or malformed itinerary structure. Please try again."
        ) from exc

    if enforce_exact_days and len(itinerary.days) != preferences.num_days:
        raise GeminiUpstreamError(
            f"Gemini returned {len(itinerary.days)} day(s) instead of the requested {preferences.num_days} day(s)."
        )

    return reconcile_itinerary(itinerary, preferences=preferences)


def reconcile_itinerary(
    itinerary: GeneratedItinerary,
    *,
    preferences: ItineraryGenerateRequest,
) -> GeneratedItinerary:
    """Enforce sequential dates, non-empty disclaimers, and exact mathematical budget totals."""
    reconciled_days = []
    total_activities = 0.0
    total_food = 0.0
    total_transport = 0.0
    total_accommodation = 0.0

    for idx, day in enumerate(itinerary.days):
        day_date = (preferences.start_date + timedelta(days=idx)).isoformat()
        breakdown = day.daily_expense_breakdown
        day_act = round(float(breakdown.activities_inr), 2)
        day_food = round(float(breakdown.food_inr), 2)
        day_trans = round(float(breakdown.transport_inr), 2)
        day_accom = round(float(breakdown.accommodation_inr), 2)
        day_total = round(day_act + day_food + day_trans + day_accom, 2)

        total_activities += day_act
        total_food += day_food
        total_transport += day_trans
        total_accommodation += day_accom

        reconciled_days.append(
            day.model_copy(
                update={
                    "day_number": idx + 1,
                    "date": day_date,
                    "estimated_daily_expense_inr": day_total,
                    "daily_expense_breakdown": ExpenseBreakdown(
                        activities_inr=day_act,
                        food_inr=day_food,
                        transport_inr=day_trans,
                        accommodation_inr=day_accom,
                    ),
                }
            )
        )

    category_totals = ExpenseBreakdown(
        activities_inr=round(total_activities, 2),
        food_inr=round(total_food, 2),
        transport_inr=round(total_transport, 2),
        accommodation_inr=round(total_accommodation, 2),
    )
    estimated_total = round(
        category_totals.activities_inr
        + category_totals.food_inr
        + category_totals.transport_inr
        + category_totals.accommodation_inr,
        2,
    )
    target_budget = round(float(preferences.budget_inr), 2)
    within_budget = estimated_total <= target_budget

    budget_note = itinerary.budget_summary.budget_note.strip()
    if not budget_note:
        budget_note = (
            "Estimated total fits within your target INR budget."
            if within_budget
            else "Estimated total exceeds your target budget; consider budget stays or public transport."
        )

    disclaimer = itinerary.budget_summary.disclaimer.strip() or DEFAULT_BUDGET_DISCLAIMER
    accuracy_disclaimer = itinerary.accuracy_disclaimer.strip() or DEFAULT_ACCURACY_DISCLAIMER

    end_date = (preferences.start_date + timedelta(days=len(reconciled_days) - 1)).isoformat()

    return itinerary.model_copy(
        update={
            "starting_location": preferences.starting_location,
            "start_date": preferences.start_date.isoformat(),
            "end_date": end_date,
            "num_days": len(reconciled_days),
            "pace": preferences.pace,
            "days": reconciled_days,
            "budget_summary": BudgetSummary(
                target_budget_inr=target_budget,
                estimated_total_inr=estimated_total,
                within_budget=within_budget,
                budget_note=budget_note,
                disclaimer=disclaimer,
                category_totals=category_totals,
            ),
            "accuracy_disclaimer": accuracy_disclaimer,
        }
    )


def _to_response(record: StoredItineraryRecord, owner_token: str | None = None) -> ItineraryResponse:
    return ItineraryResponse(
        itinerary_id=record.itinerary_id,
        current_revision=record.current_revision,
        detected_language=record.detected_language,  # type: ignore[arg-type]
        language_name=record.language_name,
        model=record.model,
        preferences=record.preferences,
        itinerary=record.itinerary,
        revisions=record.revisions,
        created_at=record.created_at,
        updated_at=record.updated_at,
        owner_token=owner_token,
    )


class ItineraryService:
    """Service coordinating structured Gemini itinerary generation, customization, and persistence."""

    def __init__(
        self,
        *,
        store: ItineraryStore,
        gemini_service: GeminiService,
        max_output_tokens: int | None = None,
    ) -> None:
        self.store = store
        self.gemini_service = gemini_service
        self.max_output_tokens = (
            max_output_tokens if max_output_tokens is not None else _read_max_output_tokens()
        )

    @staticmethod
    def _detect_request_language(
        *,
        sample_text: str,
        preferred: LanguageInput,
    ):
        return resolve_language(sample_text, preferred=preferred)

    def generate(
        self,
        request: ItineraryGenerateRequest,
        *,
        owner_token: str | None = None,
    ) -> ItineraryResponse:
        """Generate a new structured Karnataka itinerary and persist it."""
        sample_text = request.custom_instructions or " ".join(
            [request.starting_location, *request.destinations, *request.interests]
        )
        lang_result = self._detect_request_language(
            sample_text=sample_text,
            preferred=request.language,
        )
        system_instruction = build_itinerary_system_instruction(lang_result.code)
        prompt = build_generation_prompt(request)

        ai_result = self.gemini_service.generate_structured_json(
            prompt,
            response_schema=GeneratedItinerary,
            system_instruction=system_instruction,
            temperature=0.35,
            max_output_tokens=self.max_output_tokens,
        )
        validated = parse_and_validate_itinerary(
            ai_result.reply,
            preferences=request,
            enforce_exact_days=True,
        )

        stored, generated_token = self.store.create_itinerary(
            owner_token=owner_token,
            preferences=request,
            itinerary=validated,
            detected_language=lang_result.code,
            language_name=lang_result.name,
            model=ai_result.model,
        )
        return _to_response(stored, owner_token=generated_token)

    def regenerate(
        self,
        request: ItineraryRegenerateRequest,
        *,
        owner_token: str | None,
    ) -> ItineraryResponse:
        """Regenerate an existing owned itinerary, creating a new revision."""
        # Verify ownership BEFORE calling Gemini so unauthorized callers cannot spend quota.
        existing = self.store.get_itinerary(request.itinerary_id, owner_token)
        updated_prefs = existing.preferences
        if request.custom_instructions is not None:
            updated_prefs = updated_prefs.model_copy(
                update={"custom_instructions": request.custom_instructions}
            )

        preferred_lang: LanguageInput = (
            request.language
            if request.language != "auto"
            else existing.preferences.language
        )
        sample_text = (
            request.custom_instructions
            or updated_prefs.custom_instructions
            or " ".join([updated_prefs.starting_location, *updated_prefs.destinations])
        )
        lang_result = self._detect_request_language(
            sample_text=sample_text,
            preferred=preferred_lang,
        )
        system_instruction = build_itinerary_system_instruction(lang_result.code)
        prompt = build_generation_prompt(updated_prefs)

        ai_result = self.gemini_service.generate_structured_json(
            prompt,
            response_schema=GeneratedItinerary,
            system_instruction=system_instruction,
            temperature=0.45,
            max_output_tokens=self.max_output_tokens,
        )
        validated = parse_and_validate_itinerary(
            ai_result.reply,
            preferences=updated_prefs,
            enforce_exact_days=True,
        )

        updated = self.store.save_revision(
            itinerary_id=existing.itinerary_id,
            owner_token=owner_token,
            action="regenerate",
            instruction=request.custom_instructions,
            preferences=updated_prefs,
            itinerary=validated,
            detected_language=lang_result.code,
            language_name=lang_result.name,
            model=ai_result.model,
        )
        return _to_response(updated)

    def customize(
        self,
        request: ItineraryCustomizeRequest,
        *,
        owner_token: str | None,
    ) -> ItineraryResponse:
        """Modify an existing owned itinerary using natural-language instructions."""
        # Verify ownership BEFORE calling Gemini.
        existing = self.store.get_itinerary(request.itinerary_id, owner_token)
        if request.language != "auto":
            lang_result = self._detect_request_language(
                sample_text=request.instruction,
                preferred=request.language,
            )
        else:
            detected_from_instruction = self._detect_request_language(
                sample_text=request.instruction,
                preferred="auto",
            )
            if (
                detected_from_instruction.code == "en"
                and existing.detected_language in ("kn", "kn-Latn")
            ):
                lang_result = self._detect_request_language(
                    sample_text=request.instruction,
                    preferred=existing.detected_language,  # type: ignore[arg-type]
                )
            else:
                lang_result = detected_from_instruction
        system_instruction = build_itinerary_system_instruction(lang_result.code)
        prompt = build_customization_prompt(
            preferences=existing.preferences,
            current_itinerary=existing.itinerary,
            instruction=request.instruction,
        )

        ai_result = self.gemini_service.generate_structured_json(
            prompt,
            response_schema=GeneratedItinerary,
            system_instruction=system_instruction,
            temperature=0.25,
            max_output_tokens=self.max_output_tokens,
        )
        validated = parse_and_validate_itinerary(
            ai_result.reply,
            preferences=existing.preferences,
            enforce_exact_days=False,
        )
        updated_prefs = existing.preferences.model_copy(update={"num_days": len(validated.days)})

        updated = self.store.save_revision(
            itinerary_id=existing.itinerary_id,
            owner_token=owner_token,
            action="customize",
            instruction=request.instruction,
            preferences=updated_prefs,
            itinerary=validated,
            detected_language=lang_result.code,
            language_name=lang_result.name,
            model=ai_result.model,
        )
        return _to_response(updated)
