import { useQuery } from "@tanstack/react-query";
import { SAMPLE_METRICS, type MetricStatus } from "./sampleData";

export interface MetricsData {
  metrics: MetricStatus[];
  /** True while serving sample data; the page labels it as such. */
  isSample: boolean;
}

/**
 * Single swap point for real data. When Lakebase is live, replace the
 * body with:
 *   const metrics = await (await fetch("/api/wealth/metrics")).json();
 *   ...then fetch /api/wealth/metrics/{key}/history per metric and merge.
 *   return { metrics, isSample: false };
 * The page consumes MetricsData either way.
 */
async function fetchMetrics(): Promise<MetricsData> {
  return { metrics: SAMPLE_METRICS, isSample: true };
}

export function useMetrics() {
  return useQuery({ queryKey: ["wealth", "metrics"], queryFn: fetchMetrics });
}
