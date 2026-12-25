
import { useQuery } from "@tanstack/react-query";
import { SAMPLE_METRICS, type MetricStatus } from "./sampleData";

/**
 * Single swap point for real data. When Lakebase is live, replace the
 * body with:
 *   const metrics = await (await fetch("/api/wealth/metrics")).json();
 *   ...then fetch /api/wealth/metrics/{key}/history per metric and merge.
 * The page consumes MetricStatus[] either way.
 */
async function fetchMetrics(): Promise<MetricStatus[]> {
  return SAMPLE_METRICS;
}

export function useMetrics() {
  return useQuery({ queryKey: ["wealth", "metrics"], queryFn: fetchMetrics });
}
