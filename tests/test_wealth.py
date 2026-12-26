from datetime import date
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app
from app.modules.wealth.routes import (
    Comparison,
    DefinitionIn,
    Kind,
    ValueIn,
    derive_status,
    get_session,
)

client = TestClient(app)


def test_status_goals_and_unset_have_none():
    assert derive_status(Kind.goal, 207.5, Comparison.lte, 240) is None
    assert derive_status(Kind.metric, None, None, 1) is None
    assert derive_status(Kind.metric, 6, Comparison.gte, None) is None


def test_status_binary():
    assert derive_status(Kind.metric, 6, Comparison.gte, 6) == "on_track"
    assert derive_status(Kind.metric, 6, Comparison.gte, 5) == "behind"
    assert derive_status(Kind.metric, -1, Comparison.lte, -1.2) == "on_track"
    assert derive_status(Kind.metric, 2, Comparison.eq, 2) == "on_track"
    assert derive_status(Kind.metric, 2, Comparison.eq, 3) == "behind"


def test_value_must_be_sunday():
    ValueIn(metric_key="hindi_days_1w", week_start=date(2026, 12, 20), value=6)
    with pytest.raises(ValidationError):
        ValueIn(metric_key="hindi_days_1w", week_start=date(2026, 12, 21), value=6)
    with pytest.raises(ValidationError):
        ValueIn(metric_key="Bad Key", week_start=date(2026, 12, 20), value=6)


def test_definition_validation():
    with pytest.raises(ValidationError):
        DefinitionIn(metric_key="x", name="X", wealth="time", kind="metric",
                     unit="h", window_days=0, formula_text="f",
                     valid_from=date(2027, 1, 3))


def test_writes_fail_closed_without_key(monkeypatch):
    monkeypatch.delenv("ZUG_API_KEY", raising=False)
    r = client.post("/api/wealth/values", json={
        "metric_key": "hindi_days_1w", "week_start": "2026-12-20", "value": 6})
    assert r.status_code == 503



def _override(session):
    app.dependency_overrides[get_session] = lambda: session


def teardown_function():
    app.dependency_overrides.clear()


def test_scd2_close_and_insert(monkeypatch):
    monkeypatch.setenv("ZUG_API_KEY", "test-key")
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
                          "valid_from": "2027-01-03"})
    assert r.status_code == 201
    assert r.json() == {"metric_key": "sleep_avg_1w", "version": 2}
    assert current.is_current is False
    assert str(current.valid_to) == "2027-01-03"
    added = session.add.call_args.args[0]
    assert added.version == 2 and added.is_current is True


def test_value_upsert(monkeypatch):
    monkeypatch.setenv("ZUG_API_KEY", "test-key")
    session = MagicMock()
    _override(session)
    r = client.post("/api/wealth/values", headers={"X-API-Key": "test-key"},
                    json={"metric_key": "hindi_days_1w",
                          "week_start": "2026-12-20", "value": 6})
    assert r.status_code == 202
    stmt = session.execute.call_args.args[0]
    assert "ON CONFLICT" in str(stmt.compile(
        dialect=__import__("sqlalchemy.dialects.postgresql",
                           fromlist=["dialect"]).dialect()))


def test_list_metrics_and_history_mocked(monkeypatch):
    monkeypatch.setenv("ZUG_API_KEY", "test-key")
    from decimal import Decimal
    row = {"metric_key": "hindi_days_1w", "name": "Hindi", "wealth": "mental",
           "kind": "metric", "unit": "days", "target_value": Decimal(6),
           "comparison": "gte", "window_days": 7, "aggregation": "sum",
           "formula_text": "f", "definition_version": 1,
           "latest_week": date(2026, 12, 20), "latest_value": Decimal(6),
           "status": "on_track"}
    session = MagicMock()
    session.execute.return_value.mappings.return_value.all.return_value = [row]
    point = MagicMock(week_start=date(2026, 12, 20), value=Decimal(6),
                      source="manual")
    session.scalars.return_value.all.return_value = [point]
    _override(session)
    r = client.get("/api/wealth/metrics", headers={"X-API-Key": "test-key"})
    assert r.status_code == 200 and r.json()[0]["status"] == "on_track"
    r = client.get("/api/wealth/metrics/hindi_days_1w/history",
                   headers={"X-API-Key": "test-key"})
    assert r.json() == [{"week_start": "2026-12-20", "value": 6.0,
                         "source": "manual"}]


def test_metrics_503_when_db_unconfigured(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("PGHOST", raising=False)
    monkeypatch.setenv("ZUG_API_KEY", "test-key")
    r = client.get("/api/wealth/metrics", headers={"X-API-Key": "test-key"})
    assert r.status_code == 503


def test_value_unknown_metric_key_rejected(monkeypatch):
    monkeypatch.setenv("ZUG_API_KEY", "test-key")
    session = MagicMock()
    session.scalar.return_value = None  # no definition for the key
    _override(session)
    r = client.post("/api/wealth/values", headers={"X-API-Key": "test-key"},
                    json={"metric_key": "typo_metric",
                          "week_start": "2026-12-20", "value": 6})
    assert r.status_code == 422
    assert "typo_metric" in r.json()["detail"]
    session.execute.assert_not_called()
    session.commit.assert_not_called()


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
    monkeypatch.setenv("ZUG_API_KEY", "test-key")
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
    monkeypatch.setenv("ZUG_API_KEY", "test-key")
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
