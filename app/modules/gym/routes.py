"""Gym module — /api/gym/*

Planned behavior (stub for now):
- GET  /api/gym/today        Today's brief: next workout in the
                             Leg -> Chest -> Back rotation, target weights
                             from last session's "can do", rack heights,
                             elliptical finisher. One screen at the rack.
- POST /api/gym/sessions     Log a completed (or partial) session. Partial
                             sessions count and advance the rotation;
                             unfinished lifts carry to that type's return.
                             Writes are idempotent via a client-supplied key
                             so a repeated "log it" cannot double-log.
- GET  /api/gym/progression  Per-lift history over months, stalled lifts,
                             volume per muscle group.

Data is pushed in through this API (Databricks Free Edition restricts
outbound internet, so the app never pulls from external services).
"""

from enum import Enum
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter()


class WorkoutType(str, Enum):
    leg = "leg"
    chest = "chest"
    back = "back"


class LiftTarget(BaseModel):
    name: str
    target_weight: Optional[float] = Field(
        default=None, description="Target weight from last session's 'can do'"
    )
    sets: int
    reps: int
    rack_height: Optional[str] = Field(
        default=None, description="Rack pin height, e.g. 'safeties 13, cups 23'"
    )


class TodayBrief(BaseModel):
    workout: WorkoutType
    lifts: list[LiftTarget]
    elliptical_miles: float = 1.0
    note: str


class SessionLog(BaseModel):
    workout: WorkoutType
    idempotency_key: str = Field(description="Client-supplied dedupe key")
    completed: bool = True
    notes: Optional[str] = None
    # TODO: per-lift actuals (weight, sets, reps, can_do) once the
    # gym schema lands in Lakebase.


@router.get("/today", response_model=TodayBrief)
def today() -> TodayBrief:
    """Stub brief. TODO: derive from the most recent logged session."""
    return TodayBrief(
        workout=WorkoutType.leg,
        lifts=[],
        elliptical_miles=1.0,
        note="Stub: rotation, can-do targets, and rack heights land with the gym schema.",
    )


@router.post("/sessions", status_code=202)
def log_session(session: SessionLog) -> dict:
    """Stub log endpoint. TODO: persist to the gym schema, advance rotation."""
    return {
        "accepted": True,
        "workout": session.workout,
        "idempotency_key": session.idempotency_key,
        "note": "Stub: not yet persisted.",
    }
