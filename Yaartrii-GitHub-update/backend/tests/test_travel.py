from uuid import uuid4
from fastapi.testclient import TestClient
from backend.main import app


def test_demo_booking_retries_and_ownership(tmp_path, monkeypatch):
    monkeypatch.setenv("CHAT_DB_PATH", str(tmp_path / "demo.db"))
    with TestClient(app) as client:
        owner = {"X-Owner-Token": str(uuid4())}
        other = {"X-Owner-Token": str(uuid4())}
        service = client.get("/api/transport").json()[0]
        booking = {"service": service["id"], "reference": str(uuid4()), "day": "2099-03-15", "travellers": 2}
        url = "/api/bookings"
        created = client.post(url, json=booking, headers=owner)
        assert created.status_code == 200
        assert created.json()["total"] == 2 * service["fare"]
        assert client.post(url, json=booking, headers=owner).json() == created.json()
        assert len(client.get(url, headers=owner).json()) == 1
        assert client.post(url, json={**booking, "travellers": 3}, headers=owner).status_code == 409
        assert client.post(url, json={**booking, "day": "2000-01-01"}, headers=owner).status_code == 422
        ticket = url + "/" + booking["reference"]
        assert client.get(url, headers=other).json() == []
        assert client.delete(ticket, headers=other).status_code == 404
        assert client.delete(ticket, headers=owner).status_code == 200
        assert client.get(url, headers=owner).json()[0]["status"] == "Cancelled"
