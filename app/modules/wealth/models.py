"""SQLAlchemy models — source of truth for the wealth schema.

Design (2026-12-26): auto-increment bigint PKs on every table
(industry standard, his explicit call); raw occurrences stored in
metric_event / metric_reading, judgments derived at read time — no
weekly rollup table. Alembic migrations are hand-written against these
models; views and the partial unique index live in migrations
(autogenerate does not handle them).
"""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base  # noqa: F401  (re-exported for alembic/ERD)


class MetricDefinition(Base):
    """SCD2 definition; one current version per metric_key."""

    __tablename__ = "metric_definition"
    __table_args__ = (
        UniqueConstraint("metric_key", "version"),
        Index("metric_definition_one_current", "metric_key",
              unique=True, postgresql_where=text("is_current")),
        CheckConstraint("kind IN ('goal','metric')"),
        CheckConstraint("comparison IN ('gte','lte','eq')"),
        CheckConstraint(
            "aggregation IS NULL OR aggregation IN "
            "('count','sum','avg','latest','diff','ratio')"),
        CheckConstraint("valid_to IS NULL OR valid_to > valid_from"),
        CheckConstraint("is_current = (valid_to IS NULL)"),
        {"schema": "wealth"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    metric_key: Mapped[str] = mapped_column(String, index=True)
    version: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String)
    wealth: Mapped[str] = mapped_column(String)
    kind: Mapped[str] = mapped_column(String)
    unit: Mapped[str] = mapped_column(String)
    target_value: Mapped[float | None] = mapped_column(Numeric, nullable=True)
    comparison: Mapped[str | None] = mapped_column(String, nullable=True)
    window_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    aggregation: Mapped[str | None] = mapped_column(String, nullable=True)
    formula_text: Mapped[str] = mapped_column(Text)
    # Visibility is data: paper-facing queries filter in_paper; the app
    # shows everything. Doctor cadence rows are in_paper=false.
    in_paper: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"))
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())


class MetricEvent(Base):
    """Raw occurrence: something that happened (workout, dentist visit).

    No definition-version column — the version judging an event derives
    by temporal join on valid_from/valid_to. Unique (user_id, metric_key,
    occurred_at, source) makes ingestion idempotent per user.
    """

    __tablename__ = "metric_event"
    __table_args__ = (
        UniqueConstraint("user_id", "metric_key", "occurred_at", "source"),
        Index("metric_event_key_time", "metric_key", "occurred_at"),
        {"schema": "wealth"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("public.app_user.id"), index=True)
    metric_key: Mapped[str] = mapped_column(String)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    magnitude: Mapped[float | None] = mapped_column(Numeric, nullable=True)
    source: Mapped[str] = mapped_column(String, default="manual")
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())


class MetricExemption(Base):
    """A period where the opportunity to do a metric did not exist.

    Not a vacation table: an office closure or a week with no
    scheduled event is not a vacation, it is simply an absence.
    ``type`` says which kind of absence it was; derivation treats
    every type the same — overlapping days shrink the expected
    target for the window, and a fully exempt window is unscored
    (status NULL), never behind. The raw layer is untouched: a
    zero that week stays a raw zero, distinct from "no record".

    ``metric_key`` NULL means the exemption covers every metric
    (a vacation); set it to scope the exemption to one metric
    (an office closure exempts commute habits, not workouts).
    Dates are inclusive on both ends.
    """

    __tablename__ = "metric_exemption"
    __table_args__ = (
        CheckConstraint(
            "type IN ('vacation','office_closure','holiday',"
            "'no_scheduled_event','other')"),
        CheckConstraint("end_date >= start_date"),
        Index("metric_exemption_user_dates", "user_id",
              "start_date", "end_date"),
        {"schema": "wealth"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("public.app_user.id"), index=True)
    metric_key: Mapped[str | None] = mapped_column(String, nullable=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    type: Mapped[str] = mapped_column(String)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String, default="manual")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())


class MetricReading(Base):
    """Raw measurement: a state measured at a time (weight, savings).

    Same identity rules as MetricEvent: bigint PK, idempotent unique
    (user_id, metric_key, measured_at, source), no stored version.
    """

    __tablename__ = "metric_reading"
    __table_args__ = (
        UniqueConstraint("user_id", "metric_key", "measured_at", "source"),
        Index("metric_reading_key_time", "metric_key", "measured_at"),
        {"schema": "wealth"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("public.app_user.id"), index=True)
    metric_key: Mapped[str] = mapped_column(String)
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    value: Mapped[float] = mapped_column(Numeric)
    source: Mapped[str] = mapped_column(String, default="manual")
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())
