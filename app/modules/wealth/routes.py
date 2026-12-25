"""Wealth module — /api/wealth/*

EAV values + SCD2 definitions (docs/wealth-schema.md). Store raw weekly
values; derive judgment at read time. Goals carry no status.
"""

from datetime import date
from enum import StrEnum

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from app import db
from app.auth import require_api_key

router = APIRouter()
SCHEMA = "wealth"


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
    wealth: str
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
    wealth: str = Field(min_length=1)
    kind: Kind
    unit: str = Field(min_length=1)
    target_value: float | None = None
    comparison: Comparison | None = None
    window_days: int | None = Field(default=None, gt=0)
    aggregation: Aggregation | None = None
    formula_text: str = Field(min_length=1)
    valid_from: date


def _conn():
    try:
        return db.connection(SCHEMA)
    except ValueError:
        raise
    except RuntimeError as exc:
        raise HTTPException(503, "Database not configured.") from exc


@router.get("/metrics", response_model=list[MetricStatus])
def list_metrics() -> list[MetricStatus]:
    try:
        with _conn() as conn:
            rows = conn.execute(
                "SELECT * FROM wealth.metric_status ORDER BY wealth, name"
            ).fetchall()
            cols = [d.name for d in conn.execute(
                "SELECT * FROM wealth.metric_status LIMIT 0").description]
    except RuntimeError as exc:
        raise HTTPException(503, "Database not configured.") from exc
    out = []
    for r in rows:
        d = dict(zip(cols, r, strict=True))
        for k in ("target_value", "latest_value"):
            d[k] = float(d[k]) if d[k] is not None else None
        d["status"] = derive_status(
            d["kind"], d["target_value"], d["comparison"], d["latest_value"])
        out.append(MetricStatus(**d))
    return out


@router.get("/metrics/{key}/history", response_model=list[HistoryPoint])
def history(key: str) -> list[HistoryPoint]:
    try:
        with _conn() as conn:
            rows = conn.execute(
                "SELECT week_start, value, source FROM wealth.metric_value "
                "WHERE metric_key=%s ORDER BY week_start", (key,)).fetchall()
    except RuntimeError as exc:
        raise HTTPException(503, "Database not configured.") from exc
    return [HistoryPoint(week_start=r[0], value=float(r[1]), source=r[2])
            for r in rows]


@router.post("/values", status_code=202, dependencies=[Depends(require_api_key)])
def upsert_value(v: ValueIn) -> dict:
    """Idempotent upsert on (metric_key, week_start)."""
    try:
        with _conn() as conn:
            conn.execute(
                "INSERT INTO wealth.metric_value "
                "(metric_key, week_start, value, source) VALUES (%s,%s,%s,%s) "
                "ON CONFLICT (metric_key, week_start) DO UPDATE SET "
                "value=EXCLUDED.value, source=EXCLUDED.source, "
                "recorded_at=now()",
                (v.metric_key, v.week_start, v.value, v.source))
            conn.commit()
    except RuntimeError as exc:
        raise HTTPException(503, "Database not configured.") from exc
    return {"accepted": True, "metric_key": v.metric_key,
            "week_start": str(v.week_start)}


@router.post("/definitions", status_code=201,
             dependencies=[Depends(require_api_key)])
def new_definition(d: DefinitionIn) -> dict:
    """SCD2: close current version at valid_from, insert next version."""
    try:
        with _conn() as conn:
            row = conn.execute(
                "SELECT version FROM wealth.metric_definition "
                "WHERE metric_key=%s AND is_current", (d.metric_key,)).fetchone()
            version = (row[0] + 1) if row else 1
            if row:
                conn.execute(
                    "UPDATE wealth.metric_definition SET valid_to=%s, "
                    "is_current=false WHERE metric_key=%s AND is_current",
                    (d.valid_from, d.metric_key))
            conn.execute(
                "INSERT INTO wealth.metric_definition (metric_key,version,"
                "name,wealth,kind,unit,target_value,comparison,window_days,"
                "aggregation,formula_text,valid_from) VALUES "
                "(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (d.metric_key, version, d.name, d.wealth, d.kind, d.unit,
                 d.target_value, d.comparison, d.window_days, d.aggregation,
                 d.formula_text, d.valid_from))
            conn.commit()
    except RuntimeError as exc:
        raise HTTPException(503, "Database not configured.") from exc
    return {"metric_key": d.metric_key, "version": version}
