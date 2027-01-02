from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app
from app.modules.wealth.derive import (
    derive_expected_target,
    derive_status,
    derive_value,
    due_date,
    exempt_days,
)
from app.modules.wealth.routes import (
    Comparison,
    DefinitionIn,
    EventIn,
    ExemptionIn,
    Kind,
    ReadingIn,
    get_session,
)

client = TestClient(app)
NOW = datetime(2026, 12, 26, 12, tzinfo=UTC)


def test_status_goals_and_unset_have_none():
    assert derive_status(Kind.goal, 180, Comparison.lte, 240) is None
    assert derive_status(Kind.metric, None, None, 1) is None
    assert derive_status(Kind.metric, 6, Comparison.gte, None) is None


def test_status_binary():
    assert derive_status(Kind.metric, 6, Comparison.gte, 6) == "on_track"
    assert derive_status(Kind.metric, 6, Comparison.gte, 5) == "behind"
    assert derive_status(Kind.metric, -1, Comparison.lte, -1.2) == "on_track"
    assert derive_status(Kind.metric, 2, Comparison.eq, 2) == "on_track"
    assert derive_status(Kind.metric, 2, Comparison.eq, 3) == "behind"


def test_raw_input_validation():
    EventIn(metric_key="dentist_cleaning", occurred_at=NOW)
    ReadingIn(metric_key="body_weight", measured_at=NOW, value=228.4)
    with pytest.raises(ValidationError):
        EventIn(metric_key="Bad Key", occurred_at=NOW)
    with pytest.raises(ValidationError):
        ReadingIn(metric_key="body_weight", measured_at=NOW)  # value required


def test_definition_validation():
    with pytest.raises(ValidationError):
        DefinitionIn(metric_key="x", name="X", wealth="time", kind="metric",
                     unit="h", window_days=0, formula_text="f",
                     valid_from=date(2027, 1, 3))
    # count reads events; a goal cannot use it.
    with pytest.raises(ValidationError):
        DefinitionIn(metric_key="x", name="X", wealth="physical",
                     kind="goal", unit="visits", window_days=182,
                     aggregation="count", formula_text="f",
                     valid_from=date(2027, 1, 3))
    # count/diff need a window.
    with pytest.raises(ValidationError):
        DefinitionIn(metric_key="x", name="X", wealth="physical",
                     kind="metric", unit="visits", aggregation="count",
                     formula_text="f", valid_from=date(2027, 1, 3))
    d = DefinitionIn(metric_key="dentist_cleaning", name="Dentist",
                     wealth="physical", kind="metric", unit="visits",
                     target_value=1, comparison="gte", window_days=182,
                     aggregation="count", formula_text="f", in_paper=False,
                     valid_from=date(2026, 12, 26))
    assert d.in_paper is False


def test_derive_count_cadence():
    dentist = [datetime(2026, 7, 8, 9, tzinfo=UTC)]
    assert derive_value("count", 182, dentist, [], NOW) == 1.0
    # Window passes with no new visit -> 0 (behind), not None.
    later = NOW + timedelta(days=30)
    assert derive_value("count", 182, dentist, [], later) == 0.0
    # No events ever -> no record, status null rather than behind.
    assert derive_value("count", 182, [], [], NOW) is None
    assert due_date(182, dentist) == date(2027, 1, 6)
    assert due_date(182, []) is None


def test_derive_readings():
    rd = [(NOW - timedelta(days=10), 240.0),
          (NOW - timedelta(days=3), 229.0),
          (NOW - timedelta(days=1), 228.4)]
    assert derive_value("latest", 7, [], rd, NOW) == 228.4
    assert derive_value("avg", 7, [], rd, NOW) == pytest.approx(228.7)
    assert derive_value("sum", 7, [], rd, NOW) == pytest.approx(457.4)
    # diff: trailing 7d mean minus preceding 7d mean.
    assert derive_value("diff", 7, [], rd, NOW) == pytest.approx(-11.3)
    assert derive_value("avg", 7, [], [], NOW) is None
    assert derive_value("sum", 7, [], [(NOW - timedelta(days=30), 1)], NOW) == 0.0


def test_writes_fail_closed_without_key(monkeypatch):
    monkeypatch.delenv("ZUG_DEVS_AGENT_API_KEY", raising=False)
    monkeypatch.delenv("ZUG_TRUST_EASY_AUTH_HEADERS", raising=False)
    r = client.post("/api/wealth/events", json={
        "metric_key": "dentist_cleaning",
        "occurred_at": "2026-07-08T09:00:00Z"})
    assert r.status_code == 503


def _override(session):
    app.dependency_overrides[get_session] = lambda: session


def teardown_function():
    app.dependency_overrides.clear()


def _scalars(*lists):
    return [SimpleNamespace(all=lambda lst=lst: lst) for lst in lists]


def _def(**over):
    base = dict(metric_key="dentist_cleaning", name="Dentist cleaning",
                wealth="physical", kind="metric", unit="visits",
                target_value=Decimal(1), comparison="gte", window_days=182,
                aggregation="count", formula_text="f", in_paper=False,
                version=1, valid_from=date(2026, 12, 26), valid_to=None,
                is_current=True)
    base.update(over)
    return SimpleNamespace(**base)


def test_scd2_close_and_insert(monkeypatch):
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    session = MagicMock()
    current = MagicMock(version=1, valid_from=date(2026, 12, 13))
    session.scalar.return_value = current
    _override(session)
    r = client.post("/api/wealth/definitions", headers={"X-API-Key": "test-key"},
                    json={"metric_key": "sleep_avg_1w", "name": "Sleep",
                          "wealth": "physical", "kind": "metric",
                          "unit": "hours", "target_value": 8,
                          "comparison": "gte", "window_days": 7,
                          "aggregation": "avg", "formula_text": "avg",
                          "in_paper": False,
                          "valid_from": "2027-01-03"})
    assert r.status_code == 201
    assert r.json() == {"metric_key": "sleep_avg_1w", "version": 2}
    assert current.is_current is False
    assert str(current.valid_to) == "2027-01-03"
    added = session.add.call_args.args[0]
    assert added.version == 2 and added.is_current is True
    assert added.in_paper is False


@pytest.mark.parametrize("path,body", [
    ("/api/wealth/events",
     {"metric_key": "dentist_cleaning",
      "occurred_at": "2026-07-08T09:00:00Z", "source": "manual"}),
    ("/api/wealth/readings",
     {"metric_key": "body_weight",
      "measured_at": "2026-12-20T07:05:00Z", "value": 228.4,
      "source": "fitbit"}),
])
def test_raw_upsert_is_idempotent_shape(monkeypatch, path, body):
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    session = MagicMock()
    session.scalar.return_value = MagicMock(id=7)
    _override(session)
    r = client.post(path, headers={"X-API-Key": "test-key"}, json=body)
    assert r.status_code == 202
    stmt = session.execute.call_args.args[0]
    compiled = str(stmt.compile(
        dialect=__import__("sqlalchemy.dialects.postgresql",
                           fromlist=["dialect"]).dialect()))
    assert "ON CONFLICT" in compiled and "source" in compiled


@pytest.mark.parametrize("path,body", [
    ("/api/wealth/events",
     {"metric_key": "typo_metric", "occurred_at": "2026-07-08T09:00:00Z"}),
    ("/api/wealth/readings",
     {"metric_key": "typo_metric", "measured_at": "2026-07-08T09:00:00Z",
      "value": 1}),
])
def test_raw_unknown_metric_key_rejected(monkeypatch, path, body):
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    session = MagicMock()
    session.scalar.return_value = None
    _override(session)
    r = client.post(path, headers={"X-API-Key": "test-key"}, json=body)
    assert r.status_code == 422
    assert "typo_metric" in r.json()["detail"]
    session.execute.assert_not_called()
    session.commit.assert_not_called()


def test_list_metrics_derives_cadence_and_in_paper(monkeypatch):
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    dentist = _def()
    eye = _def(metric_key="eye_exam", name="Eye exam", window_days=365)
    event = SimpleNamespace(
        metric_key="dentist_cleaning",
        occurred_at=datetime.now(UTC) - timedelta(days=171))
    session = MagicMock()
    session.scalars.side_effect = _scalars([dentist, eye], [event], [], [])
    _override(session)
    r = client.get("/api/wealth/metrics", headers={"X-API-Key": "test-key"})
    assert r.status_code == 200
    rows = {row["metric_key"]: row for row in r.json()}
    assert rows["dentist_cleaning"]["status"] == "on_track"
    assert rows["dentist_cleaning"]["in_paper"] is False
    assert rows["dentist_cleaning"]["due_date"] is not None
    # No events ever: no record, not behind.
    assert rows["eye_exam"]["status"] is None
    assert rows["eye_exam"]["latest_value"] is None
    assert rows["eye_exam"]["due_date"] is None


def test_history_derived_weekly(monkeypatch):
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    definition = _def(metric_key="body_weight", name="Body weight",
                      kind="goal", unit="lbs", target_value=Decimal("180"),
                      comparison="lte", window_days=7, aggregation="avg",
                      in_paper=True, valid_from=date(2026, 1, 1))
    readings = [
        SimpleNamespace(measured_at=datetime(2026, 12, 7, 7,
                                             tzinfo=UTC),
                        value=Decimal("240.0")),
        SimpleNamespace(measured_at=datetime(2026, 12, 14, 7,
                                             tzinfo=UTC),
                        value=Decimal("192.0")),
    ]
    session = MagicMock()
    session.scalars.side_effect = _scalars([definition], [], readings, [])
    _override(session)
    r = client.get("/api/wealth/metrics/body_weight/history",
                   headers={"X-API-Key": "test-key"})
    assert r.status_code == 200
    points = r.json()
    assert points[0]["week_start"] == "2026-12-06"
    assert points[0]["value"] == 240.0
    assert points[0]["source"] == "derived"
    # Goals never get a status, exempt or not.
    assert points[0]["status"] is None
    assert any(pt["week_start"] == "2026-12-13" and pt["value"] == 192.0
               for pt in points)


def test_metrics_503_when_db_unconfigured(monkeypatch):
    for var in ("LAKEBASE_DATABASE_URL", "PGHOST", "DATABRICKS_CLIENT_ID",
                "LAKEBASE_ENDPOINT_RESOURCE_NAME"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    r = client.get("/api/wealth/metrics", headers={"X-API-Key": "test-key"})
    assert r.status_code == 503


def test_definition_wealth_must_be_a_pillar():
    with pytest.raises(ValidationError):
        DefinitionIn(metric_key="x", name="X", wealth="physcial",
                     kind="metric", unit="h", formula_text="f",
                     valid_from=date(2027, 1, 3))
    for pillar in ("physical", "mental", "time", "financial", "social"):
        DefinitionIn(metric_key="x", name="X", wealth=pillar, kind="metric",
                     unit="h", formula_text="f", valid_from=date(2027, 1, 3))


def _definition_payload(**over):
    body = {"metric_key": "sleep_avg_1w", "name": "Sleep",
            "wealth": "physical", "kind": "metric", "unit": "hours",
            "target_value": 8, "comparison": "gte", "window_days": 7,
            "aggregation": "avg", "formula_text": "avg",
            "valid_from": "2027-01-03"}
    body.update(over)
    return body


def test_definition_valid_from_must_follow_current(monkeypatch):
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    session = MagicMock()
    session.scalar.return_value = MagicMock(
        version=1, valid_from=date(2027, 1, 3))
    _override(session)
    r = client.post("/api/wealth/definitions",
                    headers={"X-API-Key": "test-key"},
                    json=_definition_payload(valid_from="2027-01-03"))
    assert r.status_code == 422
    assert "valid_from" in r.json()["detail"]
    session.add.assert_not_called()
    session.commit.assert_not_called()


def test_definition_concurrent_conflict_is_409(monkeypatch):
    from sqlalchemy.exc import IntegrityError
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    session = MagicMock()
    session.scalar.return_value = MagicMock(
        version=1, valid_from=date(2026, 12, 13))
    session.commit.side_effect = IntegrityError("stmt", {}, Exception("dup"))
    _override(session)
    r = client.post("/api/wealth/definitions",
                    headers={"X-API-Key": "test-key"},
                    json=_definition_payload())
    assert r.status_code == 409
    session.rollback.assert_called_once()


def test_exempt_days_unions_overlaps():
    periods = [(date(2027, 3, 1), date(2027, 3, 7)),
               (date(2027, 3, 5), date(2027, 3, 9))]
    assert exempt_days(periods, date(2027, 3, 1), date(2027, 3, 7)) == 7
    assert exempt_days(periods, date(2027, 3, 8), date(2027, 3, 14)) == 2
    assert exempt_days([], date(2027, 3, 1), date(2027, 3, 7)) == 0


def test_expected_target_scales_gte_only():
    # Fully exempt week: expected zero.
    assert derive_expected_target(2, "gte", 7, 7) == 0.0
    # Half the window exempt: target halves.
    assert derive_expected_target(4, "gte", 28, 14) == 2.0
    # No exemption: nominal target.
    assert derive_expected_target(2, "gte", 7, 0) == 2.0
    # Ceilings and exact targets never scale.
    assert derive_expected_target(2, "lte", 7, 7) is None
    assert derive_expected_target(2, "eq", 7, 7) is None
    assert derive_expected_target(None, "gte", 7, 7) is None
    assert derive_expected_target(2, "gte", None, 7) is None


def test_status_expected_zero_is_unscored_not_behind():
    # Raw 0, expected 0: the opportunity did not exist.
    assert derive_status("metric", 2, "gte", 0, 0.0) is None
    # Raw 0, expected 1 (partial exemption): a real miss.
    assert derive_status("metric", 2, "gte", 0, 1.0) == "behind"
    assert derive_status("metric", 2, "gte", 1, 1.0) == "on_track"
    # No expected given: nominal target, as before.
    assert derive_status("metric", 2, "gte", 0) == "behind"


def test_exemption_input_validation():
    ExemptionIn(start_date=date(2027, 3, 1), end_date=date(2027, 3, 7),
                type="vacation")
    ExemptionIn(metric_key="commute_habit", start_date=date(2027, 3, 1),
                end_date=date(2027, 3, 1), type="office_closure")
    with pytest.raises(ValidationError):
        ExemptionIn(start_date=date(2027, 3, 7),
                    end_date=date(2027, 3, 1), type="vacation")
    with pytest.raises(ValidationError):
        ExemptionIn(start_date=date(2027, 3, 1),
                    end_date=date(2027, 3, 7), type="snow_day")


def test_list_metrics_fully_exempt_week_unscored(monkeypatch):
    monkeypatch.setenv("ZUG_DEVS_AGENT_API_KEY", "test-key")
    habit = _def(metric_key="commute_habit", name="Commute habit",
                 wealth="mental", unit="sessions",
                 target_value=Decimal(2), window_days=7,
                 aggregation="sum", in_paper=True,
                 valid_from=date(2027, 1, 1))
    reading = SimpleNamespace(metric_key="commute_habit",
                              measured_at=datetime.now(UTC)
                              - timedelta(days=30),
                              value=Decimal(2))
    today = datetime.now(UTC).date()
    closure = SimpleNamespace(
        metric_key="commute_habit",
        start_date=today - timedelta(days=6), end_date=today)
    session = MagicMock()
    session.scalars.side_effect = _scalars(
        [habit], [], [reading], [closure])
    _override(session)
    r = client.get("/api/wealth/metrics", headers={"X-API-Key": "test-key"})
    assert r.status_code == 200
    row = r.json()[0]
    # Raw value is still 0; expected 0 makes it unscored, not behind.
    assert row["latest_value"] == 0.0
    assert row["expected_target"] == 0.0
    assert row["status"] is None
