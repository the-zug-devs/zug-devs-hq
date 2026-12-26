import { describe, expect, it } from "vitest";
import { sparklineDomain } from "./sparkline";
import type { MetricStatus } from "./sampleData";

function metric(over: Partial<MetricStatus>): MetricStatus {
  return {
    metric_key: "body_weight",
    name: "Body weight",
    wealth: "physical",
    kind: "goal",
    unit: "lbs",
    target_value: 207.5,
    comparison: "lte",
    window_days: 7,
    aggregation: "avg",
    formula_text: "f",
    in_paper: true,
    definition_version: 1,
    last_event_at: null,
    due_date: null,
    latest_week: "2026-12-13",
    latest_value: 237.8,
    status: null,
    history: [242.1, 240.2, 238.8, 237.4, 237.8].map((value, i) => ({
      week_start: `2026-11-${String(1 + i * 7).padStart(2, "0")}`,
      value,
    })),
    ...over,
  };
}

describe("sparklineDomain", () => {
  it("fits large-baseline goal data instead of scaling from 0", () => {
    const [lo, hi] = sparklineDomain(metric({}));
    // Variation must occupy most of the box: domain hugs the data,
    // nowhere near a 0 baseline.
    expect(lo).toBeGreaterThan(200);
    expect(hi - lo).toBeLessThan(10);
    expect(lo).toBeLessThan(237.4);
    expect(hi).toBeGreaterThan(242.1);
  });

  it("includes the target for scored rows so the dashed line shows", () => {
    const [lo, hi] = sparklineDomain(
      metric({
        kind: "metric",
        metric_key: "steps_avg_1w",
        target_value: 10000,
        status: "behind",
        history: [9100, 8600, 8200].map((value, i) => ({
          week_start: `2026-11-${String(1 + i * 7).padStart(2, "0")}`,
          value,
        })),
      }),
    );
    expect(lo).toBeLessThan(8200);
    expect(hi).toBeGreaterThan(10000);
  });

  it("pads a flat series so the line is not on an edge", () => {
    const [lo, hi] = sparklineDomain(
      metric({
        history: [1, 1, 1].map((value, i) => ({
          week_start: `2026-11-${String(1 + i * 7).padStart(2, "0")}`,
          value,
        })),
      }),
    );
    expect(lo).toBeLessThan(1);
    expect(hi).toBeGreaterThan(1);
  });
});
