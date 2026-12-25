"""SQLAlchemy models — source of truth for the wealth schema.

Alembic migrations are generated/hand-written against these models;
views and the partial unique index live in the initial migration
(autogenerate does not handle them).
"""

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class MetricDefinition(Base):
    __tablename__ = "metric_definition"
    __table_args__ = (
        UniqueConstraint("metric_key", "version"),
        Index("metric_definition_one_current", "metric_key",
              unique=True, postgresql_where=text("is_current")),
        CheckConstraint("kind IN ('goal','metric')"),
        CheckConstraint("comparison IN ('gte','lte','eq')"),
        CheckConstraint("valid_to IS NULL OR valid_to > valid_from"),
        CheckConstraint("is_current = (valid_to IS NULL)"),
        {"schema": "wealth"},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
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
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())


class MetricValue(Base):
    __tablename__ = "metric_value"
    __table_args__ = (
        UniqueConstraint("metric_key", "week_start"),
        Index("metric_value_key_week", "metric_key", "week_start"),
        {"schema": "wealth"},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    metric_key: Mapped[str] = mapped_column(String)
    week_start: Mapped[date] = mapped_column(Date)  # Sunday
    value: Mapped[float] = mapped_column(Numeric)
    source: Mapped[str] = mapped_column(String, default="manual")
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())
