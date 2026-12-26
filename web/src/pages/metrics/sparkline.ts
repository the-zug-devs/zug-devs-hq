import type { MetricStatus } from "./sampleData";

/**
 * Y-domain for a metric sparkline, fitted to the data (and the target,
 * when the row shows a dashed target line) with 10% padding.
 *
 * Without this, Recharts scales from 0 and large-baseline series
 * (weight ~238 lbs, net worth ~$785k, steps ~8,200) compress into a
 * near-flat line — the "extra line" under the goal cards.
 */
export function sparklineDomain(m: MetricStatus): [number, number] {
  const values = m.history.map((h) => h.value);
  if (m.kind === "metric" && m.target_value != null)
    values.push(m.target_value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min;
  // Flat series: pad by 1% of magnitude (or 0.5 near zero) so the line
  // sits mid-box instead of on an edge.
  const pad = range > 0 ? range * 0.1 : Math.max(Math.abs(max) * 0.01, 0.5);
  return [min - pad, max + pad];
}
