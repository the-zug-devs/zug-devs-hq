from datetime import date
from unittest.mock import MagicMock, patch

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


def _mock_conn(fetchone=None, fetchall=None):
    conn = MagicMock()
    conn.execute.return_value.fetchone.return_value = fetchone
    conn.execute.return_value.fetchall.return_value = fetchall or []
    cm = MagicMock()
    cm.__enter__.return_value = conn
    cm.__exit__.return_value = False
    return conn, cm


def test_scd2_close_and_insert(monkeypatch):
    monkeypatch.setenv("ZUG_API_KEY", "test-key")
    conn, cm = _mock_conn(fetchone=(1,))
    with patch("app.modules.wealth.routes.db.connection", return_value=cm):
        r = client.post("/api/wealth/definitions", headers={"X-API-Key": "test-key"},
                        json={"metric_key": "sleep_avg_1w", "name": "Sleep",
                              "wealth": "physical", "kind": "metric",
                              "unit": "hours", "target_value": 8,
                              "comparison": "gte", "window_days": 7,
                              "aggregation": "avg", "formula_text": "avg",
                              "valid_from": "2027-01-03"})
    assert r.status_code == 201
    assert r.json() == {"metric_key": "sleep_avg_1w", "version": 2}
    sql = " ".join(c.args[0] for c in conn.execute.call_args_list)
    assert "is_current=false" in sql and "INSERT INTO wealth.metric_definition" in sql


def test_value_upsert_idempotent_sql(monkeypatch):
    monkeypatch.setenv("ZUG_API_KEY", "test-key")
    conn, cm = _mock_conn()
    with patch("app.modules.wealth.routes.db.connection", return_value=cm):
        r = client.post("/api/wealth/values", headers={"X-API-Key": "test-key"},
                        json={"metric_key": "hindi_days_1w",
                              "week_start": "2026-12-20", "value": 6})
    assert r.status_code == 202
    assert "ON CONFLICT" in conn.execute.call_args.args[0]


def test_metrics_503_when_db_unconfigured(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("PGHOST", raising=False)
    assert client.get("/api/wealth/metrics").status_code == 503

def test_list_metrics_and_history_mocked():
    from decimal import Decimal
    row = ("hindi_days_1w","Hindi","mental","metric","days",Decimal(6),"gte",
           7,"sum","f",1,date(2026,12,20),Decimal(6),"on_track")
    cols = ["metric_key","name","wealth","kind","unit","target_value",
            "comparison","window_days","aggregation","formula_text",
            "definition_version","latest_week","latest_value","status"]
    conn, cm = _mock_conn(fetchall=[row])
    desc = MagicMock()
    desc.description = [MagicMock(name=c) for c in cols]
    for m, c in zip(desc.description, cols, strict=True):
        m.name = c
    conn.execute.side_effect = [MagicMock(fetchall=lambda: [row]), desc]
    with patch("app.modules.wealth.routes.db.connection", return_value=cm):
        r = client.get("/api/wealth/metrics")
    assert r.status_code == 200
    assert r.json()[0]["status"] == "on_track"
    conn2, cm2 = _mock_conn(fetchall=[(date(2026,12,20), Decimal(6), "manual")])
    with patch("app.modules.wealth.routes.db.connection", return_value=cm2):
        r = client.get("/api/wealth/metrics/hindi_days_1w/history")
    assert r.json() == [{"week_start": "2026-12-20", "value": 6.0,
                         "source": "manual"}]
