"""Wealth module — /api/wealth/*

SCD2 definitions + raw event/reading layer (docs/wealth-schema.md).
Store raw occurrences; derive judgment at read time. Goals carry no
status. in_paper=false rows (doctor cadence) are app-only: paper-facing
queries pass ?in_paper=true.
"""

from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import AuthContext, resolve_user, wealth_auth
from app.db import get_session as _get_session
from app.modules.wealth.derive import (
    derive_expected_target,
    derive_status,
    derive_value,
    due_date,
    exempt_days,
)
from app.modules.wealth.models import (
    MetricDefinition,
    MetricEvent,
    MetricExemption,
    MetricReading,
)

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
    count = "count"    # events in trailing window
    sum = "sum"        # readings in trailing window
    avg = "avg"        # readings in trailing window
    latest = "latest"  # most recent reading
    diff = "diff"      # window mean minus preceding-window mean
    ratio = "ratio"    # latest reading, stored precomputed by source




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
    in_paper: bool
    definition_version: int
    latest_week: date | None
    latest_value: float | None
    last_event_at: datetime | None
    due_date: date | None
    # Target after exemptions; 0 = expected zero, unscored.
    # None = no adjustment applies, judge against target_value.
    expected_target: float | None
    status: str | None


class HistoryPoint(BaseModel):
    week_start: date
    value: float
    source: str
    # Judged server-side so aggregations count only judged weeks:
    # status None with expected_target 0 is an exempt week, not a miss.
    expected_target: float | None = None
    status: str | None = None


class ExemptionType(StrEnum):
    vacation = "vacation"
    office_closure = "office_closure"
    holiday = "holiday"
    no_scheduled_event = "no_scheduled_event"
    other = "other"


class ExemptionIn(BaseModel):
    # None covers every metric; set to scope to one metric.
    metric_key: str | None = Field(
        default=None, pattern=r"^[a-z][a-z0-9_]*$")
    start_date: date
    end_date: date
    type: ExemptionType
    reason: str | None = None
    source: str = "manual"

    @model_validator(mode="after")
    def dates_in_order(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class ExemptionOut(BaseModel):
    id: int
    metric_key: str | None
    start_date: date
    end_date: date
    type: ExemptionType
    reason: str | None
    source: str


class EventIn(BaseModel):
    metric_key: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    occurred_at: datetime
    magnitude: float | None = None
    source: str = "manual"


class ReadingIn(BaseModel):
    metric_key: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    measured_at: datetime
    value: float
    source: str = "manual"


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
    in_paper: bool = True
    valid_from: date

    @model_validator(mode="after")
    def aggregation_fits_kind(self):
        # count reads events; goals are measured states (avg/latest).
        if self.kind == Kind.goal and self.aggregation not in (
                None, Aggregation.avg, Aggregation.latest):
            raise ValueError(
                "goal aggregation must be avg or latest "
                f"(got {self.aggregation})")
        if self.aggregation in (Aggregation.count, Aggregation.diff) \
                and self.window_days is None:
            raise ValueError(
                f"{self.aggregation} aggregation requires window_days")
        return self


def get_session():
    try:
        yield from _get_session()
    except RuntimeError as exc:
        raise HTTPException(503, "Database not configured.") from exc


SessionDep = Annotated[Session, Depends(get_session)]


def _sunday(d: date) -> date:
    return d - timedelta(days=(d.weekday() + 1) % 7)


def _raw_by_key(session, user_id: int):
    events: dict[str, list[datetime]] = {}
    for e in session.scalars(select(MetricEvent).where(
            MetricEvent.user_id == user_id)).all():
        events.setdefault(e.metric_key, []).append(e.occurred_at)
    readings: dict[str, list[tuple[datetime, float]]] = {}
    for r in session.scalars(select(MetricReading).where(
            MetricReading.user_id == user_id)).all():
        readings.setdefault(r.metric_key, []).append(
            (r.measured_at, float(r.value)))
    return events, readings


def _exemption_periods(session, user_id: int):
    """All exemption periods for the user, keyed by scope.

    Returns (global_periods, by_key): metric_key NULL covers every
    metric; a keyed period covers only that metric.
    """
    global_periods, by_key = [], {}
    for x in session.scalars(select(MetricExemption).where(
            MetricExemption.user_id == user_id)).all():
        period = (x.start_date, x.end_date)
        if x.metric_key is None:
            global_periods.append(period)
        else:
            by_key.setdefault(x.metric_key, []).append(period)
    return global_periods, by_key


def _expected(definition, target, periods, as_of: datetime):
    """Expected target for the trailing window ending at as_of."""
    if definition.window_days is None:
        return None
    window_end = as_of.date()
    window_start = window_end - timedelta(days=definition.window_days - 1)
    return derive_expected_target(
        target, definition.comparison, definition.window_days,
        exempt_days(periods, window_start, window_end))


@router.get("/metrics", response_model=list[MetricStatus])
def list_metrics(session: SessionDep,
                 auth: Annotated[AuthContext, Depends(wealth_auth(False))],
                 in_paper: bool | None = None) -> list[MetricStatus]:
    """Current definitions with judgment derived from the raw layer.

    ?in_paper=true is the paper-facing query; default returns all rows
    (the app shows cadence rows inside their pillar).
    """
    stmt = select(MetricDefinition).where(MetricDefinition.is_current)
    if in_paper is not None:
        stmt = stmt.where(MetricDefinition.in_paper == in_paper)
    defs = session.scalars(
        stmt.order_by(MetricDefinition.wealth, MetricDefinition.name)).all()
    user = resolve_user(session, auth)
    events, readings = _raw_by_key(session, user.id)
    global_periods, periods_by_key = _exemption_periods(session, user.id)
    now = datetime.now(UTC)
    out = []
    for d in defs:
        ev = events.get(d.metric_key, [])
        rd = readings.get(d.metric_key, [])
        value = derive_value(d.aggregation, d.window_days, ev, rd, now)
        target = float(d.target_value) if d.target_value is not None else None
        stamps = list(ev) + [t for t, _ in rd]
        expected = _expected(
            d, target,
            global_periods + periods_by_key.get(d.metric_key, []), now)
        out.append(MetricStatus(
            metric_key=d.metric_key, name=d.name, wealth=d.wealth,
            kind=d.kind, unit=d.unit, target_value=target,
            comparison=d.comparison, window_days=d.window_days,
            aggregation=d.aggregation, formula_text=d.formula_text,
            in_paper=d.in_paper, definition_version=d.version,
            latest_week=_sunday(max(stamps).date()) if stamps else None,
            latest_value=value,
            last_event_at=max(ev) if ev else None,
            due_date=due_date(d.window_days, ev)
            if d.aggregation == Aggregation.count else None,
            expected_target=expected,
            status=derive_status(d.kind, target, d.comparison, value,
                                 expected)))
    return out


@router.get("/metrics/{key}/history", response_model=list[HistoryPoint])
def history(key: str, session: SessionDep,
            auth: Annotated[AuthContext, Depends(wealth_auth(False))],
            ) -> list[HistoryPoint]:
    """Weekly judged series derived from raw events/readings.

    Each point judges the definition version valid that week, as of
    the end of the Sun–Sat week. Weeks with no derivable figure are
    omitted. Capped at the trailing 104 weeks.
    """
    defs = session.scalars(select(MetricDefinition).where(
        MetricDefinition.metric_key == key)
        .order_by(MetricDefinition.valid_from)).all()
    if not defs:
        return []
    user = resolve_user(session, auth)
    events = [e.occurred_at for e in session.scalars(
        select(MetricEvent).where(MetricEvent.metric_key == key,
                                  MetricEvent.user_id == user.id)).all()]
    readings = [(r.measured_at, float(r.value)) for r in session.scalars(
        select(MetricReading).where(MetricReading.metric_key == key,
                                    MetricReading.user_id == user.id)).all()]
    stamps = list(events) + [t for t, _ in readings]
    if not stamps:
        return []
    global_periods, periods_by_key = _exemption_periods(session, user.id)
    periods = global_periods + periods_by_key.get(key, [])
    first = _sunday(min(stamps).date())
    last = _sunday(datetime.now(UTC).date())
    points = []
    week = max(first, last - timedelta(weeks=103))
    while week <= last:
        as_of = datetime.combine(week + timedelta(days=7), time.min,
                                 tzinfo=UTC) - timedelta(seconds=1)
        version = None
        for d in defs:
            if d.valid_from <= week and (d.valid_to is None
                                         or week < d.valid_to):
                version = d
        # Backfilled raw data can predate the first definition version;
        # judge those weeks under the earliest version rather than
        # dropping them. Aggregation/window always come from the
        # current version so a sum->count switch re-derives history
        # from the raw layer instead of blanking it.
        if version is None:
            version = defs[0]
        current = defs[-1]
        if True:
            value = derive_value(current.aggregation, current.window_days,
                                 events, readings, as_of)
            if value is not None:
                target = (float(version.target_value)
                          if version.target_value is not None else None)
                expected = _expected(version, target, periods, as_of)
                points.append(HistoryPoint(
                    week_start=week, value=value, source="derived",
                    expected_target=expected,
                    status=derive_status(version.kind, target,
                                         version.comparison, value,
                                         expected)))
        week += timedelta(weeks=1)
    return points


def _require_known(session, metric_key: str) -> None:
    known = session.scalar(select(MetricDefinition.metric_key).where(
        MetricDefinition.metric_key == metric_key).limit(1))
    if known is None:
        raise HTTPException(
            422, f"Unknown metric_key {metric_key!r}: "
                 "create a definition before posting raw data.")


@router.post("/events", status_code=202)
def upsert_event(e: EventIn, session: SessionDep,
                 auth: Annotated[AuthContext, Depends(wealth_auth(True))],
                 ) -> dict:
    """Idempotent upsert on (user_id, metric_key, occurred_at, source)."""
    user = resolve_user(session, auth)
    _require_known(session, e.metric_key)
    stmt = pg_insert(MetricEvent).values(
        user_id=user.id, metric_key=e.metric_key,
        occurred_at=e.occurred_at, magnitude=e.magnitude, source=e.source)
    stmt = stmt.on_conflict_do_update(
        index_elements=["user_id", "metric_key", "occurred_at", "source"],
        set_={"magnitude": stmt.excluded.magnitude})
    session.execute(stmt)
    session.commit()
    return {"accepted": True, "metric_key": e.metric_key,
            "occurred_at": e.occurred_at.isoformat()}


@router.post("/readings", status_code=202)
def upsert_reading(r: ReadingIn, session: SessionDep,
                   auth: Annotated[AuthContext, Depends(wealth_auth(True))],
                   ) -> dict:
    """Idempotent upsert on (user_id, metric_key, measured_at, source)."""
    user = resolve_user(session, auth)
    _require_known(session, r.metric_key)
    stmt = pg_insert(MetricReading).values(
        user_id=user.id, metric_key=r.metric_key,
        measured_at=r.measured_at, value=r.value, source=r.source)
    stmt = stmt.on_conflict_do_update(
        index_elements=["user_id", "metric_key", "measured_at", "source"],
        set_={"value": stmt.excluded.value})
    session.execute(stmt)
    session.commit()
    return {"accepted": True, "metric_key": r.metric_key,
            "measured_at": r.measured_at.isoformat()}


@router.post("/definitions", status_code=201)
def new_definition(d: DefinitionIn, session: SessionDep,
                   auth: Annotated[AuthContext, Depends(wealth_auth(True))],
                   ) -> dict:
    """SCD2: close current version at valid_from, insert next version.

    Definitions are global (shared by all users) for now; per-user
    definitions are a future decision. The caller still resolves to
    an app_user so attribution/owner gating stays uniform.
    """
    resolve_user(session, auth)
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
        formula_text=d.formula_text, in_paper=d.in_paper,
        valid_from=d.valid_from, is_current=True))
    try:
        session.commit()
    except IntegrityError as exc:
        # Lost a race: concurrent post took this version / current slot.
        session.rollback()
        raise HTTPException(
            409, f"Definition for {d.metric_key!r} changed concurrently; "
                 "re-read and retry.") from exc
    return {"metric_key": d.metric_key, "version": version}


@router.get("/exemptions", response_model=list[ExemptionOut])
def list_exemptions(session: SessionDep,
                    auth: Annotated[AuthContext,
                                    Depends(wealth_auth(False))],
                    ) -> list[ExemptionOut]:
    """Exemption periods for the user, oldest first."""
    user = resolve_user(session, auth)
    rows = session.scalars(select(MetricExemption).where(
        MetricExemption.user_id == user.id)
        .order_by(MetricExemption.start_date)).all()
    return [ExemptionOut(id=x.id, metric_key=x.metric_key,
                         start_date=x.start_date, end_date=x.end_date,
                         type=x.type, reason=x.reason, source=x.source)
            for x in rows]


@router.post("/exemptions", status_code=201)
def add_exemption(x: ExemptionIn, session: SessionDep,
                  auth: Annotated[AuthContext,
                                  Depends(wealth_auth(True))]) -> dict:
    """Record a period where the opportunity did not exist.

    metric_key NULL covers every metric; a keyed exemption must name
    a known metric, same rule as raw data.
    """
    user = resolve_user(session, auth)
    if x.metric_key is not None:
        _require_known(session, x.metric_key)
    row = MetricExemption(
        user_id=user.id, metric_key=x.metric_key,
        start_date=x.start_date, end_date=x.end_date, type=x.type,
        reason=x.reason, source=x.source)
    session.add(row)
    session.commit()
    session.refresh(row)
    return {"id": row.id, "metric_key": row.metric_key,
            "start_date": row.start_date.isoformat(),
            "end_date": row.end_date.isoformat(), "type": row.type}
