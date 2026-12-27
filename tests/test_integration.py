"""Integration tests against a real (ephemeral) Postgres.

Skipped unless TEST_POSTGRES_URL points at a throwaway database —
these tests run migrations and write rows, so never point them at a
database with data you care about. Locally:

    TEST_POSTGRES_URL=postgresql://postgres@localhost:5432/zug_test \
        pytest -m integration

CI provides a postgres service container (see ci.yml). All data here
is invented test fixtures.
"""

import os
from datetime import UTC, date, datetime, timedelta

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from alembic import command

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.environ.get("TEST_POSTGRES_URL"),
        reason="TEST_POSTGRES_URL not set (ephemeral Postgres required)"),
]


def _url() -> str:
    url = os.environ["TEST_POSTGRES_URL"]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    if "sslmode=" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=disable"
    return url


@pytest.fixture(scope="module")
def migrated(monkeypatch_module=None):
    """Upgrade an empty database to head once for the module."""
    os.environ["LAKEBASE_DATABASE_URL"] = _url()
    cfg = Config("alembic.ini")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    engine = create_engine(_url())
    yield engine
    engine.dispose()


@pytest.fixture()
def session(migrated):
    factory = sessionmaker(bind=migrated, expire_on_commit=False)
    with factory() as s:
        yield s
        s.rollback()


def test_upgrade_creates_schema_and_no_seed_rows(migrated):
    insp = inspect(migrated)
    assert "app_user" in insp.get_table_names(schema="public")
    for table in ("metric_definition", "metric_event", "metric_reading"):
        assert table in insp.get_table_names(schema="wealth")
    with migrated.connect() as conn:
        count = conn.execute(text(
            "SELECT count(*) FROM wealth.metric_definition")).scalar()
    # Definitions live only in the DB, seeded privately at deploy;
    # the migration itself must seed nothing.
    assert count == 0


def test_downgrade_upgrade_roundtrip(migrated):
    cfg = Config("alembic.ini")
    command.downgrade(cfg, "base")
    insp = inspect(migrated)
    assert "metric_definition" not in insp.get_table_names(schema="wealth")
    assert "app_user" not in insp.get_table_names(schema="public")
    command.upgrade(cfg, "head")
    insp = inspect(migrated)
    assert "metric_definition" in insp.get_table_names(schema="wealth")
    assert "app_user" in insp.get_table_names(schema="public")


def _auth():
    from app.auth import AuthContext

    return AuthContext(kind="principal", entra_oid="test-oid-1",
                       display_name="Test User")


def _definition(key="workouts", target=3, aggregation="count",
                comparison="gte", window=7, valid_from=date(2026, 1, 1)):
    from app.modules.wealth.routes import DefinitionIn

    return DefinitionIn(
        metric_key=key, name="Workouts", wealth="physical",
        kind="metric", unit="sessions", target_value=target,
        comparison=comparison, window_days=window,
        aggregation=aggregation, formula_text="Sessions in window.",
        in_paper=True, valid_from=valid_from)


def test_definition_scd2_and_event_reading_upsert_idempotency(session):
    from app.modules.wealth.models import MetricEvent, MetricReading
    from app.modules.wealth.routes import (
        EventIn,
        ReadingIn,
        new_definition,
        upsert_event,
        upsert_reading,
    )

    assert new_definition(_definition(), session, _auth())["version"] == 1
    # Same definition posted again with a later valid_from closes v1
    # and opens v2 (SCD2), exactly one current row.
    out = new_definition(
        _definition(target=4, valid_from=date(2026, 2, 1)), session, _auth())
    assert out["version"] == 2

    now = datetime.now(UTC)
    event = EventIn(metric_key="workouts", occurred_at=now, source="test")
    upsert_event(event, session, _auth())
    upsert_event(event, session, _auth())  # idempotent replay
    events = session.scalars(select(MetricEvent)).all()
    assert len(events) == 1

    reading = ReadingIn(metric_key="workouts", measured_at=now,
                        value=1.0, source="test")
    upsert_reading(reading, session, _auth())
    reading.value = 2.0
    upsert_reading(reading, session, _auth())  # upsert updates in place
    readings = session.scalars(select(MetricReading)).all()
    assert len(readings) == 1
    assert float(readings[0].value) == 2.0


def test_status_derived_from_raw_events_and_readings(session):
    from app.modules.wealth.routes import (
        EventIn,
        ReadingIn,
        list_metrics,
        new_definition,
        upsert_event,
        upsert_reading,
    )

    new_definition(_definition(key="sessions", target=3), session, _auth())
    new_definition(
        _definition(key="resting_hr", target=60, aggregation="latest",
                    comparison="lte", window=None),
        session, _auth())
    now = datetime.now(UTC)
    for days_ago in (1, 2, 3):
        upsert_event(EventIn(metric_key="sessions",
                             occurred_at=now - timedelta(days=days_ago),
                             source="test"), session, _auth())
    upsert_reading(ReadingIn(metric_key="resting_hr", measured_at=now,
                             value=72.0, source="test"), session, _auth())

    by_key = {m.metric_key: m for m in list_metrics(session, _auth())}
    assert by_key["sessions"].latest_value == 3
    assert by_key["sessions"].status == "on_track"
    assert by_key["resting_hr"].latest_value == 72.0
    assert by_key["resting_hr"].status == "behind"


def test_app_user_fk_and_databricks_id_unique_nulls(session):
    from app.models import AppUser
    from app.modules.wealth.models import MetricEvent

    # Multiple NULL databricks_user_id values coexist (Postgres unique).
    session.add_all([
        AppUser(entra_oid="oid-a", databricks_user_id=None),
        AppUser(entra_oid="oid-b", databricks_user_id=None),
        AppUser(entra_oid="oid-c", databricks_user_id="dbx-1"),
    ])
    session.commit()

    # Duplicate non-null databricks_user_id is rejected.
    session.add(AppUser(entra_oid="oid-d", databricks_user_id="dbx-1"))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()

    # metric_event.user_id FK rejects unknown users.
    session.add(MetricEvent(
        user_id=999_999_999, metric_key="sessions",
        occurred_at=datetime.now(UTC), source="test"))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
