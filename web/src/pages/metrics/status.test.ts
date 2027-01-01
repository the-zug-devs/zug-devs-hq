import { describe, expect, it } from "vitest";
import { judgeStatus } from "./status";

describe("judgeStatus (mirror of backend derive_status)", () => {
  it("goals and unset inputs are unscored", () => {
    expect(judgeStatus("goal", 180, "lte", 240)).toBeNull();
    expect(judgeStatus("metric", null, null, 1)).toBeNull();
    expect(judgeStatus("metric", 6, "gte", null)).toBeNull();
    expect(judgeStatus("metric", 6, "gte", undefined)).toBeNull();
  });
  it("binary judgment per comparison", () => {
    expect(judgeStatus("metric", 6, "gte", 6)).toBe("on_track");
    expect(judgeStatus("metric", 6, "gte", 5)).toBe("behind");
    expect(judgeStatus("metric", -1, "lte", -1.2)).toBe("on_track");
    expect(judgeStatus("metric", 2, "eq", 2)).toBe("on_track");
    expect(judgeStatus("metric", 2, "eq", 3)).toBe("behind");
  });
  it("expected zero is unscored, not behind", () => {
    expect(judgeStatus("metric", 2, "gte", 0, 0)).toBeNull();
    expect(judgeStatus("metric", 2, "gte", 0, 1)).toBe("behind");
    expect(judgeStatus("metric", 2, "gte", 1, 1)).toBe("on_track");
  });
});

