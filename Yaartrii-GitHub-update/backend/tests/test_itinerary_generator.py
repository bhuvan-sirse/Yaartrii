"""Automated tests for Phase 4 personalized Karnataka itinerary generator."""

from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
import httpx2
import pytest

from backend.main import app, get_chat_store, get_itinerary_store
from backend.services.chat_store import ChatStore
from backend.services.gemini_service import (
    GeminiModelUnavailableError,
    GeminiService,
    get_gemini_service,
)
from backend.services.itinerary_store import ItineraryStore


def _build_day_dict(
    day_number: int,
    date_str: str,
    base_location: str,
    *,
    activities_cost: float = 500.0,
    food_cost: float = 1200.0,
    transport_cost: float = 1000.0,
    accommodation_cost: float = 2500.0,
) -> dict:
    """Create a valid structured ItineraryDay payload matching the Pydantic schema."""
    return {
        "day_number": day_number,
        "date": date_str,
        "theme_title": f"Day {day_number} in {base_location}",
        "base_location": base_location,
        "estimated_travel_time": "Approx. 2-3 hours local travel (estimated)",
        "transportation_suggestion": "Private cab or local auto-rickshaw",
        "morning_activities": [
            {
                "title": f"Morning Heritage Walk ({base_location})",
                "attraction_name": f"{base_location} Heritage Complex",
                "description": "Explore key monuments early to avoid midday heat.",
                "recommended_duration": "2.5 hours (estimated)",
                "estimated_cost_inr": activities_cost,
                "location_query": f"{base_location} Heritage Complex, Karnataka",
                "accessibility_notes": "Mostly level stone paths with occasional steps.",
            }
        ],
        "afternoon_activities": [
            {
                "title": "Museum & Local Craft Visit",
                "attraction_name": f"{base_location} Cultural Museum",
                "description": "See regional sculptures and local artisan crafts.",
                "recommended_duration": "1.5 hours (estimated)",
                "estimated_cost_inr": 0.0,
                "location_query": f"{base_location} Museum, Karnataka",
                "accessibility_notes": "Ground-floor galleries accessible.",
            }
        ],
        "evening_activities": [
            {
                "title": "Sunset Viewpoint",
                "attraction_name": f"{base_location} Sunset Point",
                "description": "Relaxed evening views and photography.",
                "recommended_duration": "1 hour (estimated)",
                "estimated_cost_inr": 0.0,
                "location_query": f"{base_location} Sunset Point, Karnataka",
                "accessibility_notes": "Short incline; seating available near base.",
            }
        ],
        "meals": {
            "breakfast": {
                "venue_or_style": "Traditional Darshini",
                "dish_suggestions": ["Masala Dosa", "Filter Coffee"],
                "estimated_cost_inr": round(food_cost * 0.25, 2),
                "dietary_note": "Vegetarian friendly",
            },
            "lunch": {
                "venue_or_style": "Local Karnataka Thali House",
                "dish_suggestions": ["Jolada Rotti", "Bisi Bele Bath"],
                "estimated_cost_inr": round(food_cost * 0.35, 2),
                "dietary_note": "Regional meal",
            },
            "dinner": {
                "venue_or_style": "Family Restaurant",
                "dish_suggestions": ["Ragi Mudde", "Neer Dosa"],
                "estimated_cost_inr": round(food_cost * 0.40, 2),
                "dietary_note": "Light evening options available",
            },
        },
        "accommodation": {
            "area_or_style": f"Mid-range stay in {base_location} (availability not live-verified)",
            "estimated_cost_inr": accommodation_cost,
            "booking_note": "Check refundable rates directly with property.",
        },
        "estimated_daily_expense_inr": round(
            activities_cost + food_cost + transport_cost + accommodation_cost, 2
        ),
        "daily_expense_breakdown": {
            "activities_inr": activities_cost,
            "food_inr": food_cost,
            "transport_inr": transport_cost,
            "accommodation_inr": accommodation_cost,
        },
        "alternative_activities": ["Visit local spice and handicraft market"],
        "day_tips": ["Carry water, sunscreen, and modest attire for temple visits."],
    }


def _build_itinerary_json(
    *,
    trip_title: str = "Bengaluru to Hampi & Badami Heritage Circuit",
    destinations: list[str] | None = None,
    num_days: int = 2,
    start_date: str = "2026-12-20",
    target_budget_inr: float = 20000.0,
    daily_accommodation: float = 2500.0,
    corrupt_total_sum: bool = False,
) -> str:
    """Create a realistic structured JSON string mimicking Gemini's response."""
    dests = destinations or ["Hampi", "Badami"]
    days = [
        _build_day_dict(
            i + 1,
            start_date,
            dests[i % len(dests)],
            accommodation_cost=daily_accommodation,
        )
        for i in range(num_days)
    ]
    reported_total = 999999.0 if corrupt_total_sum else sum(d["estimated_daily_expense_inr"] for d in days)
    payload = {
        "trip_title": trip_title,
        "overview": "Geographically sequenced Karnataka heritage itinerary avoiding backtracking.",
        "starting_location": "Bengaluru",
        "destinations": dests,
        "start_date": start_date,
        "end_date": start_date,
        "num_days": num_days,
        "traveller_summary": "Couple (2 adults)",
        "pace": "balanced",
        "route_optimization_notes": "Starts from Bengaluru to Hampi, then continues north-west to Badami.",
        "days": days,
        "budget_summary": {
            "target_budget_inr": target_budget_inr,
            "estimated_total_inr": reported_total,
            "within_budget": reported_total <= target_budget_inr,
            "budget_note": "Estimated mid-range costs.",
            "disclaimer": "All prices and travel times are approximate estimates.",
            "category_totals": {
                "activities_inr": 0.0,
                "food_inr": 0.0,
                "transport_inr": 0.0,
                "accommodation_inr": 0.0,
            },
        },
        "local_travel_tips": ["Book KSRTC Airavat or Hosapete rail tickets early."],
        "cultural_and_safety_recommendations": ["Remove footwear at temple sanctums."],
        "packing_recommendations": ["Comfortable walking shoes and cotton clothing."],
        "accuracy_disclaimer": "No live hotel availability, ticket prices, or live maps are claimed.",
    }
    return json.dumps(payload)


def _make_fake_client(*, responses: list[str] | None = None, side_effect=None) -> MagicMock:
    client = MagicMock()
    if side_effect is not None:
        client.models.generate_content.side_effect = side_effect
    elif responses is not None:
        client.models.generate_content.side_effect = [
            SimpleNamespace(text=txt) for txt in responses
        ]
    else:
        client.models.generate_content.return_value = SimpleNamespace(
            text=_build_itinerary_json()
        )
    return client


def _make_api_error(code: int, status: str, message: str) -> genai_errors.APIError:
    return genai_errors.APIError(
        code=code,
        response_json={"error": {"code": code, "status": status, "message": message}},
    )


def _sample_request_payload(**overrides) -> dict:
    base = {
        "starting_location": "Bengaluru",
        "destinations": ["Hampi", "Badami"],
        "start_date": "2026-12-20",
        "num_days": 2,
        "num_adults": 2,
        "num_children": 0,
        "traveller_type": "couple",
        "budget_inr": 20000,
        "interests": ["Heritage and history", "Local cuisine", "Photography"],
        "pace": "balanced",
        "transportation_preference": "Train and local cab",
        "accommodation_preference": "Mid-range heritage homestay",
        "food_preferences": ["Vegetarian", "North Karnataka cuisine"],
        "accessibility_requirements": ["Minimal steep climbs"],
        "language": "auto",
        "custom_instructions": "Prefer sunrise photography at Virupaksha Temple",
    }
    base.update(overrides)
    return base


@pytest.fixture()
def temp_db(tmp_path: Path) -> Path:
    return tmp_path / "test_yatrii_phase4.db"


@pytest.fixture()
def client(temp_db: Path) -> TestClient:
    app.dependency_overrides[get_chat_store] = lambda: ChatStore(db_path=temp_db)
    app.dependency_overrides[get_itinerary_store] = lambda: ItineraryStore(db_path=temp_db)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_basic_multiday_multidestination_generation_and_budget_reconciliation(client: TestClient) -> None:
    """POST /api/itinerary/generate should return structured JSON, consecutive dates, and exact budget sums."""
    fake_client = _make_fake_client(
        responses=[
            _build_itinerary_json(
                num_days=3,
                destinations=["Mysuru", "Coorg", "Chikkamagaluru"],
                target_budget_inr=12000.0,
                daily_accommodation=2500.0,
                corrupt_total_sum=True,
            )
        ]
    )
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
        client=fake_client,
    )

    resp = client.post(
        "/api/itinerary/generate",
        json=_sample_request_payload(
            destinations=["Mysuru", "Coorg", "Chikkamagaluru"],
            num_days=3,
            budget_inr=12000,
            interests=["Nature", "Wildlife", "Hidden gems", "Local cuisine"],
        ),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["itinerary_id"]
    assert data["owner_token"]
    assert data["current_revision"] == 1
    assert data["detected_language"] == "en"

    itinerary = data["itinerary"]
    assert itinerary["num_days"] == 3
    assert [d["date"] for d in itinerary["days"]] == ["2026-12-20", "2026-12-21", "2026-12-22"]
    assert [d["day_number"] for d in itinerary["days"]] == [1, 2, 3]
    # Each mocked day sums to 500 + 1200 + 1000 + 2500 = 5200 -> 3 days = 15600 > 12000
    assert itinerary["budget_summary"]["estimated_total_inr"] == 15600.0
    assert itinerary["budget_summary"]["within_budget"] is False
    assert itinerary["budget_summary"]["category_totals"] == {
        "activities_inr": 1500.0,
        "food_inr": 3600.0,
        "transport_inr": 3000.0,
        "accommodation_inr": 7500.0,
    }
    assert "live" in itinerary["accuracy_disclaimer"].lower()

    # Verify structured JSON config was sent to Gemini.
    call_kwargs = fake_client.models.generate_content.call_args.kwargs
    assert call_kwargs["config"].response_mime_type == "application/json"


def test_multilingual_itinerary_generation_kannada_and_romanized(client: TestClient) -> None:
    """Automatic language detection and explicit overrides must work for Kannada and Romanized Kannada."""
    fake_client = _make_fake_client(
        responses=[
            _build_itinerary_json(trip_title="ಹಂಪಿ ಪ್ರವಾಸ ಯೋಜನೆ"),
            _build_itinerary_json(trip_title="Hampi & Badami Pravaasa Plan"),
        ]
    )
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
        client=fake_client,
    )

    kn_resp = client.post(
        "/api/itinerary/generate",
        headers={"X-Owner-Token": "user-kn"},
        json=_sample_request_payload(
            custom_instructions="ಹಂಪಿ ಮತ್ತು ಬಾದಾಮಿ ದೇವಾಲಯಗಳನ್ನು ತೋರಿಸಿ",
            language="auto",
        ),
    )
    assert kn_resp.status_code == 201
    assert kn_resp.json()["detected_language"] == "kn"
    assert "Kannada script" in fake_client.models.generate_content.call_args_list[0].kwargs["config"].system_instruction

    latn_resp = client.post(
        "/api/itinerary/generate",
        headers={"X-Owner-Token": "user-latn"},
        json=_sample_request_payload(
            custom_instructions="Namaskara, Hampi ge hogbeku, tumba walk beda",
            language="auto",
        ),
    )
    assert latn_resp.status_code == 201
    assert latn_resp.json()["detected_language"] == "kn-Latn"
    assert "Romanized Kannada" in fake_client.models.generate_content.call_args_list[1].kwargs["config"].system_instruction


def test_customize_and_regenerate_revisions_and_persistence(client: TestClient, temp_db: Path) -> None:
    """Customization and regeneration should create revisions, support adding days, and survive restarts."""
    # Seed Phase 3 chat data first to verify non-destructive migration / coexistence.
    chat_store = ChatStore(db_path=temp_db)
    session, _ = chat_store.create_session(owner_token="owner-1", title="Existing Chat")
    chat_store.append_turn(
        session_id=session.session_id,
        owner_token="owner-1",
        user_message="Hello",
        assistant_message="Namaskara!",
        detected_language="en",
    )

    fake_client = _make_fake_client(
        responses=[
            _build_itinerary_json(num_days=2, daily_accommodation=2500.0),
            _build_itinerary_json(
                trip_title="Cheaper 3-Day Hampi & Badami Heritage Circuit",
                num_days=3,
                daily_accommodation=1000.0,
            ),
            _build_itinerary_json(
                trip_title="Regenerated 3-Day Hampi & Badami Circuit",
                num_days=3,
                daily_accommodation=1500.0,
            ),
        ]
    )
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
        client=fake_client,
    )

    headers = {"X-Owner-Token": "owner-1"}
    created = client.post("/api/itinerary/generate", headers=headers, json=_sample_request_payload())
    assert created.status_code == 201
    itinerary_id = created.json()["itinerary_id"]

    # Customize: add one more day and make cheaper
    customized = client.post(
        "/api/itinerary/customize",
        headers=headers,
        json={"itinerary_id": itinerary_id, "instruction": "Make this trip cheaper and add one more day."},
    )
    assert customized.status_code == 200
    cust_body = customized.json()
    assert cust_body["current_revision"] == 2
    assert cust_body["itinerary"]["num_days"] == 3
    assert cust_body["preferences"]["num_days"] == 3
    assert len(cust_body["revisions"]) == 2
    assert [r["action"] for r in cust_body["revisions"]] == ["generate", "customize"]

    # Regenerate
    regenerated = client.post(
        "/api/itinerary/regenerate",
        headers=headers,
        json={"itinerary_id": itinerary_id, "custom_instructions": "Include more local restaurants"},
    )
    assert regenerated.status_code == 200
    regen_body = regenerated.json()
    assert regen_body["current_revision"] == 3
    assert [r["action"] for r in regen_body["revisions"]] == ["generate", "customize", "regenerate"]

    # Verify fresh store reload (simulating server restart) & intact Phase 3 chat data
    reloaded_itinerary_store = ItineraryStore(db_path=temp_db)
    reloaded = reloaded_itinerary_store.get_itinerary(itinerary_id, "owner-1")
    assert reloaded.current_revision == 3
    assert len(reloaded.revisions) == 3

    reloaded_chat_store = ChatStore(db_path=temp_db)
    _, chat_msgs = reloaded_chat_store.get_session_history(session.session_id, "owner-1")
    assert len(chat_msgs) == 2


def test_ownership_protection_listing_and_deletion(client: TestClient) -> None:
    """Users must not read, list, customize, regenerate, or delete another owner's itinerary."""
    fake_client = _make_fake_client(responses=[_build_itinerary_json()])
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
        client=fake_client,
    )

    created = client.post("/api/itinerary/generate", json=_sample_request_payload())
    assert created.status_code == 201
    itinerary_id = created.json()["itinerary_id"]
    owner_token = created.json()["owner_token"]
    assert owner_token

    fake_client.models.generate_content.reset_mock()

    # Missing token -> 401
    assert client.get(f"/api/itinerary/{itinerary_id}").status_code == 401
    assert client.get("/api/itinerary").status_code == 401

    # Wrong token -> 403 and Gemini must NOT be called
    wrong_headers = {"X-Owner-Token": "wrong-owner-token"}
    assert client.get(f"/api/itinerary/{itinerary_id}", headers=wrong_headers).status_code == 403
    assert (
        client.post(
            "/api/itinerary/customize",
            headers=wrong_headers,
            json={"itinerary_id": itinerary_id, "instruction": "Make cheaper"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/itinerary/regenerate",
            headers=wrong_headers,
            json={"itinerary_id": itinerary_id},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/itinerary/{itinerary_id}", headers=wrong_headers).status_code == 403
    fake_client.models.generate_content.assert_not_called()

    # Owner list & get succeed
    owner_headers = {"X-Owner-Token": owner_token}
    list_resp = client.get("/api/itinerary", headers=owner_headers)
    assert list_resp.status_code == 200
    assert [i["itinerary_id"] for i in list_resp.json()["itineraries"]] == [itinerary_id]

    get_resp = client.get(f"/api/itinerary/{itinerary_id}", headers=owner_headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["itinerary_id"] == itinerary_id

    # Owner delete succeeds -> subsequent get returns 404
    del_resp = client.delete(f"/api/itinerary/{itinerary_id}", headers=owner_headers)
    assert del_resp.status_code == 200
    assert del_resp.json() == {"deleted": True, "itinerary_id": itinerary_id}
    assert client.get(f"/api/itinerary/{itinerary_id}", headers=owner_headers).status_code == 404


def test_invalid_inputs_rejected_with_422(client: TestClient) -> None:
    """Non-positive days/budget, empty destinations, or contradictory solo counts must return 422."""
    assert client.post("/api/itinerary/generate", json=_sample_request_payload(num_days=0)).status_code == 422
    assert client.post("/api/itinerary/generate", json=_sample_request_payload(budget_inr=-500)).status_code == 422
    assert client.post("/api/itinerary/generate", json=_sample_request_payload(destinations=["  "])).status_code == 422
    assert client.post("/api/itinerary/generate", json=_sample_request_payload(starting_location="   ")).status_code == 422
    assert client.post(
        "/api/itinerary/generate",
        json=_sample_request_payload(traveller_type="solo", num_adults=2),
    ).status_code == 422
    assert client.post("/api/itinerary/generate", json=_sample_request_payload(start_date="not-a-date")).status_code == 422
    assert client.post(
        "/api/itinerary/customize",
        headers={"X-Owner-Token": "tok"},
        json={"itinerary_id": "abc", "instruction": " "},
    ).status_code == 422


def test_malformed_ai_responses_handled_safely_without_saving(client: TestClient, temp_db: Path) -> None:
    """Invalid JSON, wrong day count, or incomplete schema from Gemini must return 502 and not persist."""
    bad_json_client = _make_fake_client(responses=["{not valid json"])
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
        client=bad_json_client,
    )
    resp1 = client.post(
        "/api/itinerary/generate",
        headers={"X-Owner-Token": "safe-user"},
        json=_sample_request_payload(),
    )
    assert resp1.status_code == 502
    assert resp1.json()["error_code"] == "UPSTREAM_ERROR"

    # Wrong day count (1 day returned when 2 requested)
    wrong_days_client = _make_fake_client(responses=[_build_itinerary_json(num_days=1)])
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
        client=wrong_days_client,
    )
    resp2 = client.post(
        "/api/itinerary/generate",
        headers={"X-Owner-Token": "safe-user"},
        json=_sample_request_payload(num_days=2),
    )
    assert resp2.status_code == 502
    assert ItineraryStore(db_path=temp_db).list_itineraries("safe-user") == []


def test_gemini_transient_503_retries_and_failure_mapping(client: TestClient) -> None:
    """Transient 503 UNAVAILABLE must retry within bounds; persistent failures & 429/504 map safely."""
    transient_503 = _make_api_error(503, "UNAVAILABLE", "This model is currently experiencing high demand.")
    retrying_client = _make_fake_client(
        side_effect=[transient_503, SimpleNamespace(text=_build_itinerary_json())]
    )
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
        max_retries=2,
        retry_backoff_seconds=0.0,
        client=retrying_client,
    )

    ok_resp = client.post("/api/itinerary/generate", json=_sample_request_payload())
    assert ok_resp.status_code == 201
    assert retrying_client.models.generate_content.call_count == 2

    # Persistent 503 stops after max_retries + 1 attempts and does NOT leak secrets
    secret = "AIzaSySecretPhase4Key"
    persistent_503 = _make_api_error(503, "UNAVAILABLE", f"Overloaded ({secret})")
    failing_service = GeminiService(
        api_key=secret,
        model="gemini-3.5-flash-lite",
        max_retries=2,
        retry_backoff_seconds=0.0,
        client=_make_fake_client(side_effect=persistent_503),
    )
    with pytest.raises(GeminiModelUnavailableError) as exc_info:
        failing_service.generate_text("Hello")
    assert exc_info.value.status_code == 503
    assert "high demand" in exc_info.value.message
    assert secret not in exc_info.value.message

    # 404 NOT_FOUND must NOT retry
    not_found_client = _make_fake_client(
        side_effect=_make_api_error(404, "NOT_FOUND", "Model not found")
    )
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(
        api_key="dummy-key",
        model="gemini-missing",
        max_retries=2,
        retry_backoff_seconds=0.0,
        client=not_found_client,
    )
    resp_404 = client.post("/api/itinerary/generate", json=_sample_request_payload())
    assert resp_404.status_code == 503
    assert resp_404.json()["error_code"] == "MODEL_UNAVAILABLE"
    assert not_found_client.models.generate_content.call_count == 1

    # Timeout -> 504
    app.dependency_overrides[get_gemini_service] = lambda: GeminiService(
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
        max_retries=1,
        retry_backoff_seconds=0.0,
        client=_make_fake_client(side_effect=httpx2.ReadTimeout("timeout")),
    )
    assert client.post("/api/itinerary/generate", json=_sample_request_payload()).status_code == 504


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_GEMINI_TESTS") != "1",
    reason="Set RUN_LIVE_GEMINI_TESTS=1 to run live Gemini API itinerary tests.",
)
def test_live_gemini_itinerary_generate_customize_and_delete(client: TestClient) -> None:
    """Verify real Gemini structured JSON generation, customization, persistence, and deletion."""
    gen_resp = client.post(
        "/api/itinerary/generate",
        json=_sample_request_payload(
            destinations=["Mysuru"],
            num_days=2,
            budget_inr=15000,
            interests=["Heritage and history", "Local cuisine"],
            custom_instructions="Keep the schedule relaxed for a weekend trip.",
        ),
    )
    assert gen_resp.status_code == 201
    created = gen_resp.json()
    itinerary_id = created["itinerary_id"]
    owner_token = created["owner_token"]
    assert owner_token
    assert created["itinerary"]["num_days"] == 2
    assert len(created["itinerary"]["days"]) == 2
    assert created["itinerary"]["budget_summary"]["estimated_total_inr"] > 0

    headers = {"X-Owner-Token": owner_token}
    cust_resp = client.post(
        "/api/itinerary/customize",
        headers=headers,
        json={"itinerary_id": itinerary_id, "instruction": "Include more local restaurants and reduce travelling time."},
    )
    assert cust_resp.status_code == 200
    assert cust_resp.json()["current_revision"] == 2

    del_resp = client.delete(f"/api/itinerary/{itinerary_id}", headers=headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True
