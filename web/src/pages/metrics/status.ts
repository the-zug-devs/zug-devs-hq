/**
 * Status judgment — the one frontend copy.
 *
 * The backend authority is derive_status in
 * app/modules/wealth/derive.py; API responses already carry the
 * judged status. This mirror exists only for the two client-side
 * cases: sample data (no backend) and per-week history points
 * (the /history endpoint returns values, not statuses). Keep the
 * rule identical to the backend: goals, unset targets, and missing
 * values are unscored (null); otherwise binary on_track/behind.
 */
export type JudgedStatus = "on_track" | "behind" | null;

export function judgeStatus(
  kind: string,
  target: number | null,
  comparison: string | null,
  value: number | null | undefined,
): JudgedStatus {
  if (kind === "goal" || target == null || !comparison || value == null)
    return null;
  const ok =
    comparison === "gte"
      ? value >= target
      : comparison === "lte"
        ? value <= target
        : value === target;
  return ok ? "on_track" : "behind";
}
