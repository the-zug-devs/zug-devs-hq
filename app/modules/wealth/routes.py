"""Wealth module — /api/wealth/*

EAV values + SCD2 definitions (docs/wealth-schema.md). Store raw weekly
values; derive judgment at read time. Goals carry no status.
"""

from datetime import date
from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import require_wealth_read, require_wealth_write
from app.db import get_session as _get_session
from app.modules.wealth.models import MetricDefinition, MetricValue

router = APIRouter()
SCHEMA = "wealth"


class Wealth(StrEnum):
    """The five pillars; a typo must 422, not silently drop a metric
    from the frontend's pillar filter."""
    physical = "physical"
    mental = "mental"
    time = "time"
    financial = "financial"
    social = "social"


class Kind(StrEnum):
    goal = "goal"
    metric = "metric"


class Comparison(StrEnum):
    gte = "gte"
    lte = "lte"
    eq = "eq"


class Aggregation(StrEnum):
    sum = "sum"
    avg = "avg"
    latest = "latest"
    diff = "diff"
    ratio = "ratio"


def derive_status(kind, target, comparison, value):
    """Binary status; None for goals, unset targets, or missing values."""
    if kind == Kind.goal or target is None or value is None or comparison is None:
        return None
    ok = {
        Comparison.gte: value >= target,
        Comparison.lte: value <= target,
        Comparison.eq: value == target,
    }[Comparison(comparison)]
    return "on_track" if ok else "behind"


class MetricStatus(BaseModel):
    metric_key: str
    name: str
    wealth: Wealth
    kind: Kind
    unit: str
    target_value: float | None
    comparison: Comparison | None
    window_days: int | None
    aggregation: Aggregation | None
    formula_text: str
    definition_version: int
    latest_week: date | None
    latest_value: float | None
    status: str | None


class HistoryPoint(BaseModel):
    week_start: date
    value: float
    source: str


class ValueIn(BaseModel):
    metric_key: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    week_start: date
    value: float
    source: str = "manual"

    @field_validator("week_start")
    @classmethod
    def must_be_sunday(cls, v: date) -> date:
        if v.weekday() != 6:
            raise ValueError("week_start must be a Sunday")
        return v


class DefinitionIn(BaseModel):
    metric_key: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    name: str = Field(min_length=1)
    wealth: Wealth
    kind: Kind
    unit: str = Field(min_length=1)
    target_value: float | None = None
    comparison: Comparison | None = None
    window_days: int | None = Field(default=None, gt=0)
    aggregation: Aggregation | None = None
    formula_text: str = Field(min_length=1)
    valid_from: date



def get_session():
    try:
        yield from _get_session()
    except RuntimeError as exc:
        raise HTTPException(503, "Database not configured.") from exc


SessionDep = Annotated[Session, Depends(get_session)]


@router.get("/metrics", response_model=list[MetricStatus],
            dependencies=[Depends(require_wealth_read)])
def list_metrics(session: SessionDep) -> list[MetricStatus]:
    try:
        rows = session.execute(text(
            "SELECT * FROM wealth.metric_status ORDER BY wealth, name")
        ).mappings().all()
    except RuntimeError as exc:
        raise HTTPException(503, "Database not configured.") from exc
    out = []
    for r in rows:
        d = dict(r)
        for k in ("target_value", "latest_value"):
            d[k] = float(d[k]) if d[k] is not None else None
        d["status"] = derive_status(
            d["kind"], d["target_value"], d["comparison"], d["latest_value"])
        out.append(MetricStatus(**d))
    return out


@router.get("/metrics/{key}/history", response_model=list[HistoryPoint],
            dependencies=[Depends(require_wealth_read)])
def history(key: str, session: SessionDep) -> list[HistoryPoint]:
    rows = session.scalars(
        select(MetricValue).where(MetricValue.metric_key == key)
        .order_by(MetricValue.week_start)).all()
    return [HistoryPoint(week_start=r.week_start, value=float(r.value),
                         source=r.source) for r in rows]


@router.post("/values", status_code=202, dependencies=[Depends(require_wealth_write)])
def upsert_value(v: ValueIn, session: SessionDep) -> dict:
    """Idempotent upsert on (metric_key, week_start).

    Rejects values for metric keys with no definition (422, matching
    FastAPI's validation style) instead of storing orphans the read
    views would never surface.
    """
    known = session.scalar(select(MetricDefinition.metric_key).where(
        MetricDefinition.metric_key == v.metric_key).limit(1))
    if known is None:
        raise HTTPException(
            422, f"Unknown metric_key {v.metric_key!r}: "
                 "create a definition before posting values.")
    stmt = pg_insert(MetricValue).values(
        metric_key=v.metric_key, week_start=v.week_start,
        value=v.value, source=v.source)
    stmt = stmt.on_conflict_do_update(
        index_elements=["metric_key", "week_start"],
        set_={"value": stmt.excluded.value, "source": stmt.excluded.source})
    session.execute(stmt)
    session.commit()
    return {"accepted": True, "metric_key": v.metric_key,
            "week_start": str(v.week_start)}


@router.post("/definitions", status_code=201,
             dependencies=[Depends(require_wealth_write)])
def new_definition(d: DefinitionIn,
                   session: SessionDep) -> dict:
    """SCD2: close current version at valid_from, insert next version."""
    current = session.scalar(select(MetricDefinition).where(
        MetricDefinition.metric_key == d.metric_key,
        MetricDefinition.is_current))
    if current is not None and d.valid_from <= current.valid_from:
        # Would violate valid_to > valid_from when closing the current
        # row; say so as a 422 instead of surfacing a 500 constraint hit.
        raise HTTPException(
            422, f"valid_from {d.valid_from} must be after the current "
                 f"definition's valid_from {current.valid_from}.")
    version = current.version + 1 if current else 1
    if current:
        current.valid_to = d.valid_from
        current.is_current = False
        session.flush()
    session.add(MetricDefinition(
        metric_key=d.metric_key, version=version, name=d.name,
        wealth=d.wealth, kind=d.kind, unit=d.unit,
        target_value=d.target_value, comparison=d.comparison,
        window_days=d.window_days, aggregation=d.aggregation,
        formula_text=d.formula_text, valid_from=d.valid_from,
        is_current=True))
    try:
        session.commit()
    except IntegrityError as exc:
        # Lost a race: concurrent post took this version / current slot.
        session.rollback()
        raise HTTPException(
            409, f"Definition for {d.metric_key!r} changed concurrently; "
                 "re-read and retry.") from exc
    return {"metric_key": d.metric_key, "version": version}
