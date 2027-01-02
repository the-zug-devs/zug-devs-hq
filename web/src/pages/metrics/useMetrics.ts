import { useQuery } from "@tanstack/react-query";
import { SAMPLE_METRICS, type MetricStatus } from "./sampleData";

export interface MetricsData {
  metrics: MetricStatus[];
  /** True while serving sample data; the page labels it as such. */
  isSample: boolean;
}

type ApiMetric = Omit<MetricStatus, "history">;
type HistoryPoint = { week_start: string; value: number };

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`${path} -> ${res.status}`);
  return (await res.json()) as T;
}

/**
 * Real data from the wealth API (Lakebase-backed since Jan 2027):
 * definitions + derived status from /metrics, weekly series merged
 * in from /metrics/{key}/history. Falls back to the invented sample
 * persona — labeled as such on the page — when the API is
 * unreachable or returns no definitions (local dev without a DB).
 */
async function fetchMetrics(): Promise<MetricsData> {
  try {
    const apiMetrics = await getJson<ApiMetric[]>("/api/wealth/metrics");
    if (apiMetrics.length === 0) {
      return { metrics: SAMPLE_METRICS, isSample: true };
    }
    const metrics = await Promise.all(
      apiMetrics.map(async (m): Promise<MetricStatus> => {
        let history: HistoryPoint[] = [];
        try {
          history = await getJson<HistoryPoint[]>(
            `/api/wealth/metrics/${m.metric_key}/history`,
          );
        } catch {
          history = [];
        }
        return { ...m, history };
      }),
    );
    return { metrics, isSample: false };
  } catch {
    return { metrics: SAMPLE_METRICS, isSample: true };
  }
}

export function useMetrics() {
  return useQuery({ queryKey: ["wealth", "metrics"], queryFn: fetchMetrics });
}
