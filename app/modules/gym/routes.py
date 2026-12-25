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

from enum import StrEnum

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.auth import require_api_key

router = APIRouter()


class WorkoutType(StrEnum):
    leg = "leg"
    chest = "chest"
    back = "back"


class LiftTarget(BaseModel):
    name: str
    target_weight: float | None = Field(
        default=None, description="Target weight from last session's 'can do'"
    )
    sets: int
    reps: int
    rack_height: str | None = Field(
        default=None, description="Rack pin height, e.g. 'safeties 13, cups 23'"
    )


class TodayBrief(BaseModel):
    workout: WorkoutType
    lifts: list[LiftTarget]
    elliptical_miles: float = 1.0
    note: str


class SessionLog(BaseModel):
    workout: WorkoutType
    idempotency_key: str = Field(min_length=1, description="Client-supplied dedupe key")
    completed: bool = True
    notes: str | None = None
    # TODO: per-lift actuals (weight, sets, reps, can_do) once the
    # gym schema lands in Lakebase. Idempotency: the schema must put a
    # UNIQUE constraint on idempotency_key and treat a conflict as
    # "already logged" (return the original result), not an error.


@router.get("/today", response_model=TodayBrief)
def today() -> TodayBrief:
    """Stub brief. TODO: derive from the most recent logged session."""
    return TodayBrief(
        workout=WorkoutType.leg,
        lifts=[],
        elliptical_miles=1.0,
        note="Stub: rotation and targets land with the gym schema.",
    )


@router.post(
    "/sessions", status_code=202, dependencies=[Depends(require_api_key)]
)
def log_session(session: SessionLog) -> dict:
    """Stub log endpoint. TODO: persist to the gym schema, advance rotation."""
    return {
        "accepted": True,
        "workout": session.workout,
        "idempotency_key": session.idempotency_key,
        "note": "Stub: not yet persisted.",
    }


class LiftProgression(BaseModel):
    name: str
    points: list[dict] = Field(
        default_factory=list,
        description="Dated top-set / can-do points, oldest first",
    )


class Progression(BaseModel):
    lifts: list[LiftProgression]
    note: str


@router.get("/progression", response_model=Progression)
def progression() -> Progression:
    """Stub progression. TODO: per-lift history from the gym schema."""
    return Progression(
        lifts=[],
        note="Stub: progression history lands with the gym schema.",
    )
