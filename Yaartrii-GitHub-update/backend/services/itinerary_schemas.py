"""Pydantic schemas for personalized Karnataka travel itinerary generation, customization, and API responses."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

try:
    from backend.services.language_service import LanguageCode, LanguageInput
except ModuleNotFoundError:
    from services.language_service import LanguageCode, LanguageInput

TravellerType = Literal["solo", "couple", "family", "friends", "group"]
TravelPace = Literal["relaxed", "balanced", "adventurous"]
RevisionAction = Literal["generate", "regenerate", "customize"]

STANDARD_INTERESTS: tuple[str, ...] = (
    "Heritage and history",
    "Nature",
    "Adventure",
    "Wildlife",
    "Beaches",
    "Temples and spirituality",
    "Local cuisine",
    "Photography",
    "Shopping",
    "Relaxation",
    "Hidden gems",
)

_INTEREST_ALIASES: dict[str, str] = {
    "heritage": "Heritage and history",
    "history": "Heritage and history",
    "heritage and history": "Heritage and history",
    "heritage_and_history": "Heritage and history",
    "nature": "Nature",
    "adventure": "Adventure",
    "wildlife": "Wildlife",
    "beaches": "Beaches",
    "beach": "Beaches",
    "temples": "Temples and spirituality",
    "spirituality": "Temples and spirituality",
    "temples and spirituality": "Temples and spirituality",
    "temples_and_spirituality": "Temples and spirituality",
    "local cuisine": "Local cuisine",
    "local_cuisine": "Local cuisine",
    "food": "Local cuisine",
    "cuisine": "Local cuisine",
    "photography": "Photography",
    "shopping": "Shopping",
    "relaxation": "Relaxation",
    "hidden gems": "Hidden gems",
    "hidden_gems": "Hidden gems",
}


def _clean_string_list(values: list[str], *, max_items: int, item_max_len: int = 80) -> list[str]:
    """Strip blank entries, truncate safely, and preserve first-seen order without duplicates."""
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in values:
        item = " ".join(str(raw).split())
        if not item:
            continue
        item = item[:item_max_len]
        key = item.casefold()
        if key not in seen:
            seen.add(key)
            cleaned.append(item)
        if len(cleaned) >= max_items:
            break
    return cleaned


def normalize_interest(raw: str) -> str:
    """Map known interest variants/keys to canonical labels while preserving clean custom entries."""
    cleaned = " ".join(raw.split())
    if not cleaned:
        return ""
    return _INTEREST_ALIASES.get(cleaned.lower(), cleaned[:80])


class ItineraryGenerateRequest(BaseModel):
    """User preferences and trip constraints for generating a Karnataka itinerary."""

    starting_location: str = Field(..., min_length=1, max_length=120, description="Origin city/town.")
    destinations: list[str] = Field(
        ...,
        min_length=1,
        max_length=10,
        description="One or more Karnataka destinations to visit.",
    )
    start_date: date = Field(..., description="Trip start date in YYYY-MM-DD format.")
    num_days: int = Field(..., ge=1, le=30, description="Total trip duration in days.")
    num_adults: int = Field(..., ge=1, le=50, description="Number of adult travellers.")
    num_children: int = Field(default=0, ge=0, le=50, description="Number of child travellers.")
    traveller_type: TravellerType | None = Field(
        default=None,
        description="solo, couple, family, friends, or group (auto-inferred if omitted).",
    )
    budget_inr: float = Field(..., gt=0, le=50_000_000, description="Total target trip budget in INR.")
    interests: list[str] = Field(
        default_factory=list,
        max_length=15,
        description="Selected travel interests (supports multiple values).",
    )
    pace: TravelPace = Field(default="balanced", description="relaxed, balanced, or adventurous.")
    transportation_preference: str | None = Field(default=None, max_length=120)
    accommodation_preference: str | None = Field(default=None, max_length=120)
    food_preferences: list[str] = Field(default_factory=list, max_length=10)
    accessibility_requirements: list[str] = Field(default_factory=list, max_length=10)
    language: LanguageInput = Field(
        default="auto",
        description="Preferred output language ('auto', 'en', 'kn', or 'kn-Latn').",
    )
    custom_instructions: str | None = Field(default=None, max_length=2000)

    @field_validator("starting_location")
    @classmethod
    def validate_starting_location(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("starting_location must not be empty or whitespace only.")
        return cleaned

    @field_validator("destinations")
    @classmethod
    def validate_destinations(cls, values: list[str]) -> list[str]:
        cleaned = _clean_string_list(values, max_items=10, item_max_len=100)
        if not cleaned:
            raise ValueError("destinations must contain at least one non-empty destination.")
        return cleaned

    @field_validator("interests")
    @classmethod
    def validate_interests(cls, values: list[str]) -> list[str]:
        normalized = [normalize_interest(v) for v in values]
        return _clean_string_list(normalized, max_items=15, item_max_len=80)

    @field_validator("food_preferences", "accessibility_requirements")
    @classmethod
    def validate_preference_lists(cls, values: list[str]) -> list[str]:
        return _clean_string_list(values, max_items=10, item_max_len=80)

    @field_validator("transportation_preference", "accommodation_preference", "custom_instructions")
    @classmethod
    def clean_optional_strings(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        return cleaned or None

    @model_validator(mode="after")
    def resolve_and_validate_traveller_type(self) -> "ItineraryGenerateRequest":
        total_travellers = self.num_adults + self.num_children
        if self.traveller_type is None:
            if total_travellers == 1:
                self.traveller_type = "solo"
            elif self.num_adults == 2 and self.num_children == 0:
                self.traveller_type = "couple"
            elif self.num_children > 0:
                self.traveller_type = "family"
            else:
                self.traveller_type = "group"
        elif self.traveller_type == "solo" and total_travellers > 1:
            raise ValueError("traveller_type 'solo' cannot have more than 1 total traveller.")
        elif self.traveller_type == "couple" and (self.num_adults != 2 or self.num_children != 0):
            raise ValueError("traveller_type 'couple' requires exactly 2 adults and 0 children.")
        return self


class ItineraryRegenerateRequest(BaseModel):
    """Request to regenerate an existing saved itinerary with optional updated notes/language."""

    itinerary_id: str = Field(..., min_length=1, max_length=128)
    language: LanguageInput = Field(default="auto")
    custom_instructions: str | None = Field(default=None, max_length=2000)

    @field_validator("itinerary_id")
    @classmethod
    def clean_itinerary_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("itinerary_id must not be blank.")
        return cleaned

    @field_validator("custom_instructions")
    @classmethod
    def clean_custom_instructions(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        return cleaned or None


class ItineraryCustomizeRequest(BaseModel):
    """Request to modify an existing itinerary using natural-language instructions."""

    itinerary_id: str = Field(..., min_length=1, max_length=128)
    instruction: str = Field(..., min_length=2, max_length=2000)
    language: LanguageInput = Field(default="auto")

    @field_validator("itinerary_id")
    @classmethod
    def clean_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("itinerary_id must not be blank.")
        return cleaned

    @field_validator("instruction")
    @classmethod
    def clean_instruction(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("instruction must not be empty.")
        return cleaned


class ExpenseBreakdown(BaseModel):
    """Categorized estimated expenses in INR."""

    activities_inr: float = Field(..., ge=0)
    food_inr: float = Field(..., ge=0)
    transport_inr: float = Field(..., ge=0)
    accommodation_inr: float = Field(..., ge=0)


class ItineraryActivity(BaseModel):
    """Single scheduled attraction or activity block suitable for timeline & map cards."""

    title: str
    attraction_name: str
    description: str
    recommended_duration: str
    estimated_cost_inr: float = Field(..., ge=0)
    location_query: str
    accessibility_notes: str


class MealRecommendation(BaseModel):
    """Estimated meal suggestion for a specific time of day."""

    venue_or_style: str
    dish_suggestions: list[str]
    estimated_cost_inr: float = Field(..., ge=0)
    dietary_note: str


class DayMeals(BaseModel):
    """Breakfast, lunch, and dinner recommendations for one itinerary day."""

    breakfast: MealRecommendation
    lunch: MealRecommendation
    dinner: MealRecommendation


class AccommodationRecommendation(BaseModel):
    """Estimated stay recommendation for the night (non-live availability)."""

    area_or_style: str
    estimated_cost_inr: float = Field(..., ge=0)
    booking_note: str


class ItineraryDay(BaseModel):
    """Full day-by-day schedule, transport, meals, stay, and budget breakdown."""

    day_number: int = Field(..., ge=1)
    date: str
    theme_title: str
    base_location: str
    estimated_travel_time: str
    transportation_suggestion: str
    morning_activities: list[ItineraryActivity]
    afternoon_activities: list[ItineraryActivity]
    evening_activities: list[ItineraryActivity]
    meals: DayMeals
    accommodation: AccommodationRecommendation
    estimated_daily_expense_inr: float = Field(..., ge=0)
    daily_expense_breakdown: ExpenseBreakdown
    alternative_activities: list[str]
    day_tips: list[str]


class BudgetSummary(BaseModel):
    """Trip-level estimated budget summary reconciled against day totals."""

    target_budget_inr: float = Field(..., ge=0)
    estimated_total_inr: float = Field(..., ge=0)
    within_budget: bool
    budget_note: str
    disclaimer: str
    category_totals: ExpenseBreakdown


class GeneratedItinerary(BaseModel):
    """Structured Karnataka itinerary JSON returned by Gemini and validated server-side."""

    trip_title: str
    overview: str
    starting_location: str
    destinations: list[str]
    start_date: str
    end_date: str
    num_days: int = Field(..., ge=1)
    traveller_summary: str
    pace: TravelPace
    route_optimization_notes: str
    days: list[ItineraryDay] = Field(..., min_length=1)
    budget_summary: BudgetSummary
    local_travel_tips: list[str]
    cultural_and_safety_recommendations: list[str]
    packing_recommendations: list[str]
    accuracy_disclaimer: str


class ItineraryRevisionItem(BaseModel):
    """Revision audit metadata for an itinerary."""

    revision_number: int
    action: RevisionAction
    instruction: str | None = None
    detected_language: str
    model: str
    created_at: str


class ItinerarySummaryResponse(BaseModel):
    """Compact summary item for listing saved itineraries."""

    itinerary_id: str
    trip_title: str
    starting_location: str
    destinations: list[str]
    start_date: str
    end_date: str
    num_days: int
    target_budget_inr: float
    estimated_total_inr: float
    detected_language: LanguageCode
    language_name: str
    current_revision: int
    created_at: str
    updated_at: str


class ItineraryListResponse(BaseModel):
    """Response containing all saved itineraries owned by the caller."""

    itineraries: list[ItinerarySummaryResponse]


class ItineraryResponse(BaseModel):
    """Full persisted itinerary response returned by generate, regenerate, customize, and get."""

    itinerary_id: str
    current_revision: int
    detected_language: LanguageCode
    language_name: str
    model: str
    preferences: ItineraryGenerateRequest
    itinerary: GeneratedItinerary
    revisions: list[ItineraryRevisionItem] = Field(default_factory=list)
    created_at: str
    updated_at: str
    owner_token: str | None = Field(
        default=None,
        description="Generated ownership token when created without an X-Owner-Token header.",
    )


class DeleteItineraryResponse(BaseModel):
    """Confirmation returned after deleting an itinerary."""

    deleted: bool
    itinerary_id: str
