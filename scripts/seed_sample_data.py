#!/usr/bin/env python3
"""Seed the DEV environment with generic sample data.

Dev is a show-off environment: it must only ever contain invented
sample data, never a copy of prod. The Lakebase dev branch is
created from an EMPTY prod branch (see zug-devs-infra dev.tf), then
this script seeds generic definitions + a few invented events and
readings so the Metrics page demos well.

Safety: refuses to run unless /api/health reports
environment=dev. The agent key must be the DEV key
(dev-zug-devs-agent-api-key in Key Vault), distinct from prod.

Usage:
  ZUG_API_BASE=https://<dev-app-fqdn> \
  ZUG_DEVS_AGENT_API_KEY=<dev key> \
  python3 scripts/seed_sample_data.py
"""

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import UTC, date, datetime, timedelta

BASE = os.environ["ZUG_API_BASE"].rstrip("/")
KEY = os.environ["ZUG_DEVS_AGENT_API_KEY"]

# Generic invented persona — describes nobody. Keep it that way.
DEFINITIONS = [
    {
        "metric_key": "sample_workouts",
        "name": "Workouts in the last 28 days",
        "wealth": "physical",
        "kind": "metric",
        "unit": "workouts",
        "target_value": 12,
        "comparison": "gte",
        "window_days": 28,
        "aggregation": "count",
        "formula_text": "Count of workout events in the last 28 days",
        "in_paper": True,
        "valid_from": "2026-01-01",
    },
    {
        "metric_key": "sample_weight",
        "name": "Body weight (7-day average)",
        "wealth": "physical",
        "kind": "goal",
        "unit": "lbs",
        "target_value": 180,
        "comparison": "lte",
        "window_days": 7,
        "aggregation": "avg",
        "formula_text": "Mean of weight readings in the last 7 days",
        "in_paper": True,
        "valid_from": "2026-01-01",
    },
    {
        "metric_key": "sample_reading",
        "name": "Reading sessions in the last 7 days",
        "wealth": "mental",
        "kind": "metric",
        "unit": "sessions",
        "target_value": 5,
        "comparison": "gte",
        "window_days": 7,
        "aggregation": "count",
        "formula_text": "Count of reading events in the last 7 days",
        "in_paper": True,
        "valid_from": "2026-01-01",
    },
    {
        "metric_key": "sample_savings",
        "name": "Savings balance",
        "wealth": "financial",
        "kind": "goal",
        "unit": "USD",
        "target_value": 250000,
        "comparison": "gte",
        "window_days": 30,
        "aggregation": "latest",
        "formula_text": "Latest savings balance reading",
        "in_paper": True,
        "valid_from": "2026-01-01",
    },
]


def call(method: str, path: str, body: dict | None = None) -> int:
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", "X-API-Key": KEY},
        method=method,
    )
    try:
        with urllib.request.urlopen(req) as r:
            return r.status
    except urllib.error.HTTPError as e:
        print(path, e.code, e.read().decode()[:200])
        if e.code not in (409, 422):
            sys.exit(1)
        return e.code


def main() -> None:
    # Hard guard: sample data only ever lands in dev.
    with urllib.request.urlopen(BASE + "/api/health") as r:
        health = json.loads(r.read())
    if health.get("environment") != "dev":
        sys.exit(
            f"Refusing to seed: /api/health environment="
            f"{health.get('environment')!r}, expected 'dev'."
        )

    for d in DEFINITIONS:
        print(d["metric_key"], call("POST", "/api/wealth/definitions", d))

    now = datetime.now(UTC)
    for i in range(12):
        occurred = now - timedelta(days=i * 2 + 1)
        call(
            "POST",
            "/api/wealth/events",
            {
                "metric_key": "sample_workouts",
                "occurred_at": occurred.isoformat(),
                "source": "sample-seed",
            },
        )
    for i in range(5):
        occurred = now - timedelta(days=i)
        call(
            "POST",
            "/api/wealth/events",
            {
                "metric_key": "sample_reading",
                "occurred_at": occurred.isoformat(),
                "source": "sample-seed",
            },
        )
    for i, value in enumerate([192.4, 192.1, 191.8]):
        call(
            "POST",
            "/api/wealth/readings",
            {
                "metric_key": "sample_weight",
                "measured_at": (now - timedelta(days=i)).isoformat(),
                "value": value,
                "source": "sample-seed",
            },
        )
    call(
        "POST",
        "/api/wealth/readings",
        {
            "metric_key": "sample_savings",
            "measured_at": now.isoformat(),
            "value": 205400,
            "source": "sample-seed",
        },
    )
    print("Sample seed complete (dev only).", date.today().isoformat())


if __name__ == "__main__":
    main()
