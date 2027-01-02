/**
 * Status judgment — the one frontend copy.
 *
 * The backend authority is derive_status in
 * app/modules/wealth/derive.py; API responses already carry the
 * judged status. This mirror exists only for the two client-side
 * case: sample data (no backend). Keep the rule identical to the
 * backend: goals, unset targets, and missing values are unscored
 * (null); an expected target of 0 (fully exempt window) is also
 * unscored; otherwise binary on_track/behind.
 */
export type JudgedStatus = "on_track" | "behind" | null;

export function judgeStatus(
  kind: string,
  target: number | null,
  comparison: string | null,
  value: number | null | undefined,
  expectedTarget?: number | null,
): JudgedStatus {
  if (kind === "goal" || target == null || !comparison || value == null)
    return null;
  const judged = expectedTarget ?? target;
  if (judged === 0) return null;
  const ok =
    comparison === "gte"
      ? value >= judged
      : comparison === "lte"
        ? value <= judged
        : value === judged;
  return ok ? "on_track" : "behind";
}
