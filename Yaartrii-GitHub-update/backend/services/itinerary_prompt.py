"""System instructions and user prompt builders for structured Karnataka itinerary generation and customization."""

from __future__ import annotations

import json

try:
    from backend.services.itinerary_schemas import (
        GeneratedItinerary,
        ItineraryGenerateRequest,
    )
    from backend.services.language_service import LanguageCode
except ModuleNotFoundError:
    from services.itinerary_schemas import (
        GeneratedItinerary,
        ItineraryGenerateRequest,
    )
    from services.language_service import LanguageCode

KARNATAKA_ITINERARY_SYSTEM_PROMPT = """You are Yatrii AI's expert Karnataka trip planner.
Generate practical, geographically optimized, day-by-day Karnataka itineraries as valid JSON matching the requested schema.

GEOGRAPHICAL & ROUTE OPTIMIZATION:
- Order destinations and daily attractions geographically from the starting location to avoid unnecessary backtracking.
- Group nearby attractions together into logical morning, afternoon, and evening blocks.
- Account for realistic road/rail travel times across Karnataka (e.g., Bengaluru -> Mysuru ~3-3.5h; Bengaluru -> Hampi ~6-7h; Mangaluru -> Udupi ~1.5h; Coorg/Chikkamagaluru ghat roads slower in monsoon).

PERSONALIZATION & CONSTRAINTS:
- Tailor the plan to num_adults, num_children, traveller_type, budget_inr, interests, pace (relaxed/balanced/adventurous), food_preferences, transportation_preference, accommodation_preference, and accessibility_requirements.
- Include authentic regional Karnataka food suggestions (breakfast, lunch, dinner) matching food_preferences.
- Provide practical alternative activities (e.g., indoor/low-exertion backups), cultural & safety advice, and packing recommendations tailored to the travel month/season and Karnataka region.
- For each activity, provide a clean `location_query` (e.g., "Chennakeshava Temple, Belur, Karnataka") suitable for future map geocoding.

ACCURACY, BUDGETING & HONESTY RULES:
- Return exact JSON matching the schema with `days` length equal to the requested `num_days` (unless a customization instruction explicitly adds or removes days).
- Keep all expense figures in INR realistic and internally consistent:
  - `estimated_daily_expense_inr` MUST equal `activities_inr + food_inr + transport_inr + accommodation_inr`.
  - `budget_summary.estimated_total_inr` MUST equal the sum of all days' `estimated_daily_expense_inr`.
- Clearly label costs, visit durations, and travel times as approximate estimates.
- NEVER invent verified hotel room availability, live ticket prices, exact current opening hours, or live bus/train schedules.
- NEVER claim live map routing or real-time traffic/transit data is connected; advise verifying official portals (KSRTC, Indian Railways, ASI, Jungle Lodges & Resorts, Karnataka Tourism)."""

_ITINERARY_LANGUAGE_RULES: dict[LanguageCode, str] = {
    "en": (
        "LANGUAGE RULE: Keep JSON field names strictly in English as defined by the schema, "
        "and write all text values (titles, descriptions, meal recommendations, tips, disclaimers) in clear, natural English."
    ),
    "kn": (
        "LANGUAGE RULE: Keep JSON field names strictly in English as defined by the schema, "
        "and write all human-readable text values (titles, descriptions, meal names, tips, packing notes, disclaimers) "
        "in natural, polite Kannada script (ಕನ್ನಡ ಲಿಪಿ)."
    ),
    "kn-Latn": (
        "LANGUAGE RULE: Keep JSON field names strictly in English as defined by the schema, "
        "and write all human-readable text values in natural, conversational Romanized Kannada "
        "(Kannada written using English/Latin letters, e.g., 'Belagge Virupaksha Devalaya nodi, madhyana local oota maadi'). "
        "Do NOT switch to Kannada script."
    ),
}


def build_itinerary_system_instruction(language_code: LanguageCode) -> str:
    """Combine Karnataka planning expertise with the target output language rule."""
    return f"{KARNATAKA_ITINERARY_SYSTEM_PROMPT}\n\n{_ITINERARY_LANGUAGE_RULES[language_code]}"


def build_generation_prompt(
    request: ItineraryGenerateRequest,
    *,
    extra_instructions: str | None = None,
) -> str:
    """Build a structured prompt from user itinerary preferences."""
    interests_text = ", ".join(request.interests) if request.interests else "Balanced Karnataka sightseeing & local culture"
    food_text = ", ".join(request.food_preferences) if request.food_preferences else "No strict restriction (highlight local Karnataka specialties)"
    access_text = ", ".join(request.accessibility_requirements) if request.accessibility_requirements else "None specified"

    custom_notes = extra_instructions if extra_instructions is not None else request.custom_instructions
    lines = [
        "Plan a personalized Karnataka itinerary with these exact parameters:",
        f"- Starting location: {request.starting_location}",
        f"- Destinations: {', '.join(request.destinations)}",
        f"- Start date: {request.start_date.isoformat()}",
        f"- Duration: {request.num_days} day(s)",
        f"- Travellers: {request.num_adults} adult(s), {request.num_children} child(ren) (type: {request.traveller_type})",
        f"- Total target budget (INR): {request.budget_inr:.0f}",
        f"- Interests: {interests_text}",
        f"- Travel pace: {request.pace}",
        f"- Transportation preference: {request.transportation_preference or 'Flexible / best suited for route'}",
        f"- Accommodation preference: {request.accommodation_preference or 'Matched to budget'}",
        f"- Food preferences: {food_text}",
        f"- Accessibility requirements: {access_text}",
        f"- Additional custom instructions: {custom_notes or 'None'}",
        "",
        "Requirements:",
        f"1. Generate exactly {request.num_days} day object(s) in `days`, numbered 1 to {request.num_days} with consecutive dates starting {request.start_date.isoformat()}.",
        "2. Optimize the route geographically between the starting location and destinations to minimize backtracking.",
        "3. Keep `budget_summary.target_budget_inr` equal to the user's target budget and aim to stay within budget unless physically impossible, explaining any trade-offs honestly in `budget_summary.budget_note`.",
        "4. Populate every day with morning_activities, afternoon_activities, evening_activities, meals (breakfast/lunch/dinner), accommodation, daily_expense_breakdown, alternative_activities, and day_tips.",
    ]
    return "\n".join(lines)


def build_customization_prompt(
    *,
    preferences: ItineraryGenerateRequest,
    current_itinerary: GeneratedItinerary,
    instruction: str,
) -> str:
    """Build a targeted modification prompt preserving unchanged itinerary details."""
    current_json = json.dumps(current_itinerary.model_dump(mode="json"), ensure_ascii=False)
    prefs_summary = (
        f"Origin: {preferences.starting_location}; Destinations: {', '.join(preferences.destinations)}; "
        f"Start date: {preferences.start_date.isoformat()}; Original days: {preferences.num_days}; "
        f"Travellers: {preferences.num_adults} adults, {preferences.num_children} children ({preferences.traveller_type}); "
        f"Target budget INR: {preferences.budget_inr:.0f}; Pace: {preferences.pace}; "
        f"Interests: {', '.join(preferences.interests) or 'General'}; "
        f"Food: {', '.join(preferences.food_preferences) or 'Any'}; "
        f"Accessibility: {', '.join(preferences.accessibility_requirements) or 'None'}."
    )

    return (
        "Modify the existing Karnataka itinerary below according to the user's customization instruction.\n\n"
        f"ORIGINAL USER PREFERENCES:\n{prefs_summary}\n\n"
        f"CUSTOMIZATION INSTRUCTION:\n{instruction}\n\n"
        "EDITING RULES:\n"
        "1. Preserve unchanged days, stops, meals, accommodations, and details wherever possible.\n"
        "2. Only add or remove days if the customization instruction asks to change trip length (e.g., 'Add one more day'); otherwise keep the same number of days.\n"
        "3. Recompute consecutive dates from start_date and ensure all daily/total INR expense breakdowns remain mathematically accurate.\n"
        "4. Maintain geographical route efficiency and all accuracy/non-live-data disclaimers.\n\n"
        f"CURRENT ITINERARY JSON:\n{current_json}"
    )
