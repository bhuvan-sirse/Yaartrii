"""Fictional transport inventory and browser-owned demo reservations."""
from datetime import date, datetime, timedelta, timezone
from contextlib import closing
import sqlite3
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
if __package__:
    from .services.chat_store import hash_owner_token, resolve_db_path
    from .services.database import open_database
else:
    from services.chat_store import hash_owner_token, resolve_db_path
    from services.database import open_database

router = APIRouter(prefix="/api", tags=["Travel demo"])
# Fares are fictional INR per traveller for a one-way journey.
SERVICES = [
    ("bus-1", "Bus", "Bengaluru", "Mysuru", "08:30", 320),
    ("train-1", "Train", "Bengaluru", "Mysuru", "10:15", 240),
    ("bus-2", "Bus", "Mysuru", "Madikeri", "09:00", 290),
    ("cab-1", "Shared cab", "Madikeri", "Mysuru", "15:00", 650),
    ("train-2", "Train", "Mysuru", "Bengaluru", "17:10", 250),
    ("bus-3", "Bus", "Bengaluru", "Hampi", "07:15", 720),
    ("bus-4", "Bus", "Hampi", "Bengaluru", "16:30", 720),
    ("cab-2", "Shared cab", "Udupi", "Gokarna", "09:45", 850),
]
services = {r[0]: dict(zip(("id", "mode", "origin", "destination", "departure", "fare"), r)) for r in SERVICES}

def owner(x_owner_token: str = Header(min_length=16, max_length=256)):
    return hash_owner_token(x_owner_token)

def connect():
    db = open_database(resolve_db_path())
    db.execute("""CREATE TABLE IF NOT EXISTS demo_bookings (
        owner TEXT, reference TEXT, service TEXT, day TEXT, travellers INTEGER,
        total INTEGER, status TEXT, PRIMARY KEY(owner, reference))""")
    db.execute("""CREATE TABLE IF NOT EXISTS traveller_profiles (
        owner TEXT PRIMARY KEY, name TEXT, home TEXT)""")
    return db

class Reservation(BaseModel):
    reference: UUID
    service: str
    day: date
    travellers: int = Field(ge=1, le=8)

class Profile(BaseModel):
    name: str = Field(max_length=80)
    home: str = Field(max_length=100)

@router.get("/transport")
def transport():
    return list(services.values())

@router.get("/profile")
def read_profile(user: str = Depends(owner)):
    with closing(connect()) as db:
        row = db.execute("SELECT name, home FROM traveller_profiles WHERE owner=?", (user,)).fetchone()
        return dict(row) if row else {"name": "", "home": ""}

@router.put("/profile")
def save_profile(body: Profile, user: str = Depends(owner)):
    with closing(connect()) as db, db:
        db.execute("INSERT OR REPLACE INTO traveller_profiles VALUES (?,?,?)", (user, body.name.strip(), body.home.strip()))
    return {"name": body.name.strip(), "home": body.home.strip()}

def booking(row):
    return {**services[row["service"]], **{k: row[k] for k in ("reference", "day", "travellers", "total", "status")}}

@router.get("/bookings")
def bookings(user: str = Depends(owner)):
    with closing(connect()) as db:
        return [booking(row) for row in db.execute("SELECT * FROM demo_bookings WHERE owner=? ORDER BY rowid DESC", (user,))]

@router.post("/bookings")
def reserve(body: Reservation, user: str = Depends(owner)):
    service = services.get(body.service)
    if not service:
        raise HTTPException(404, "Unknown demo service")
    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    if body.day < today:
        raise HTTPException(422, "Choose today or a later travel date")
    key = (user, str(body.reference))
    with closing(connect()) as db, db:
        db.execute("INSERT OR IGNORE INTO demo_bookings VALUES (?,?,?,?,?,?,?)",
                   (*key, body.service, body.day.isoformat(), body.travellers, service["fare"] * body.travellers, "Confirmed"))
        row = db.execute("SELECT * FROM demo_bookings WHERE owner=? AND reference=?", key).fetchone()
        if (row["service"], row["day"], row["travellers"]) != (body.service, body.day.isoformat(), body.travellers):
            raise HTTPException(409, "This reference belongs to a different reservation")
        return booking(row)

@router.delete("/bookings/{reference}")
def cancel(reference: UUID, user: str = Depends(owner)):
    with closing(connect()) as db, db:
        changed = db.execute("UPDATE demo_bookings SET status='Cancelled' WHERE owner=? AND reference=?", (user, str(reference)))
        if not changed.rowcount:
            raise HTTPException(404, "Reservation not found")
    return {"status": "Cancelled"}

