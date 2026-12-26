
// SAMPLE DATA — shaped exactly like the wealth API
// (GET /api/wealth/metrics -> MetricStatus[], plus history points from
// GET /api/wealth/metrics/{key}/history). Swap `fetchMetrics` in
// useMetrics.ts for real fetches when Lakebase is live; nothing else changes.
//
// Latest week mirrors the recorded Sunday check of Dec 20, 2026
// (week starting Sun Dec 13): weight 237.8 (+0.4), RHR 61.6,
// net worth $784,763.17, 9 weekly on track / 8 behind; app tiles
// add 3 on-track doctor cadence rows (in_paper=false counts in the
// app) = 12 on track / 8 behind (+1 vs prior week).
// Earlier weeks are plausible sample series, not recorded history.

import type { components } from "@/lib/api-types";

type ApiMetricStatus = components["schemas"]["MetricStatus"];

/**
 * API MetricStatus (generated from OpenAPI — wealth/kind/comparison are
 * real enums there) narrowed where the API is loose (status is
 * `string | null` server-side) and extended with the history points the
 * page merges in from /history. One definition, no hand-duplicated copy
 * to drift.
 */
export type MetricStatus = Omit<ApiMetricStatus, "status"> & {
  status: "on_track" | "behind" | null;
  history: { week_start: string; value: number }[];
};

// Sample series weeks only — the page derives its weeks from the data.
const WEEKS = [
  "2026-09-27","2026-10-04","2026-10-11","2026-10-18","2026-10-25",
  "2026-11-01","2026-11-08","2026-11-15","2026-11-22","2026-11-29",
  "2026-12-06","2026-12-13",
];

function hist(values: number[]) {
  return values.map((value, i) => ({ week_start: WEEKS[i], value }));
}
function derive(m: Omit<MetricStatus, "status" | "latest_week" | "latest_value">): MetricStatus {
  const last = m.history[m.history.length - 1];
  let status: MetricStatus["status"] = null;
  if (m.kind === "metric" && m.target_value != null && m.comparison && last) {
    const ok = m.comparison === "gte" ? last.value >= m.target_value
      : m.comparison === "lte" ? last.value <= m.target_value
      : last.value === m.target_value;
    status = ok ? "on_track" : "behind";
  }
  return { ...m, latest_week: last?.week_start ?? null,
           latest_value: last?.value ?? null, status };
}
type Seed = [string,string,MetricStatus["wealth"],MetricStatus["kind"],string,
  number|null,MetricStatus["comparison"],number,string,number[]];
const S: Seed[] = [
  // Goals — no verdict, ever.
  ["body_weight","Body weight","physical","goal","lbs",207.5,"lte",7,"Weekly average of logged weigh-ins; plateau goal.",
    [242.1,241.6,241.9,240.8,240.2,239.7,239.9,238.8,238.4,238.9,237.4,237.8]],
  ["resting_heart_rate","Resting heart rate","physical","goal","bpm",55,"lte",7,"Weekly average over days with data.",
    [63.4,63.1,62.8,62.9,62.4,62.6,62.1,62.3,61.9,62.2,61.8,61.6]],
  ["net_worth","Net worth","financial","goal","USD",1000000,"gte",7,"Sunday Simplifi snapshot; ladder goal.",
    [742310,748920,739540,751280,758640,749870,763210,770480,766930,778150,780420,784763.17]],
  // Physical scored — 1 of 6 on track on Dec 20.
  ["weight_change_1w","Weight change in the last week","physical","metric","lbs",-1,"lte",7,"This week avg minus last week avg; + = gained.",
    [-0.5,0.3,-0.8,-1.1,-0.6,0.2,-0.4,-1.0,-0.4,0.5,-0.5,0.4]],
  ["sleep_avg_1w","Avg sleep per night in the last week","physical","metric","hours",7.8333,"gte",7,"Avg nightly asleep hours; target 7h50m.",
    [7.1,7.3,7.0,7.4,7.2,7.5,7.3,7.6,7.2,7.4,7.3,7.2]],
  ["workouts_4w","Workouts in the last 4 weeks","physical","metric","sessions",9,"gte",28,"Trailing 4-week sum; vacation-adjusted.",
    [9,9,8,9,8,7,8,8,7,7,7,7]],
  ["steps_avg_1w","Avg steps per day in the last week","physical","metric","steps",10000,"gte",7,"Weekly average daily steps.",
    [9100,8800,9400,8600,8200,8900,8400,8700,8100,8500,8300,8200]],
  ["days_on_plan_1w","Days on-plan in the last week","physical","metric","days",7,"gte",7,"Fri–Thu count; social meals never break a day.",
    [6,5,6,7,6,6,5,6,6,7,6,6]],
  ["supplement_days_4w","Supplement days in the last 4 weeks","physical","metric","days",24,"gte",28,"Distinct supplement days; 1 miss/week allowed.",
    [22,23,24,24,25,24,24,25,24,24,24,24]],
  // Mental scored — 6 of 6 on track on Dec 20.
  ["journal_entries_4w","Journal entries in the last 4 weeks","mental","metric","entries",1,"gte",28,"Distinct completed journal due dates.",
    [1,1,0,1,1,1,1,1,1,1,1,1]],
  ["hindi_days_1w","Days I practiced Hindi in the last week","mental","metric","days",6,"gte",7,"Duolingo completed-lesson days, Sun–Sat.",
    [5,6,6,4,6,6,5,6,6,6,5,6]],
  ["therapy_sessions_14d","Therapy sessions in the last 14 days","mental","metric","sessions",1,"gte",14,"Strict trailing 14 days; vacation-aware.",
    [1,1,1,1,1,1,1,1,1,1,1,1]],
  ["train_breathing_1w","Train breathing in the last week","mental","metric","sessions",2,"gte",7,"Current week vs 2; vacation-aware.",
    [2,2,1,2,2,2,2,2,2,2,2,2]],
  ["meditative_baths_4w","Meditative baths in the last 4 weeks","mental","metric","baths",10,"gte",28,"10 of 12 scheduled; vacation-adjusted.",
    [8,9,9,10,10,11,10,10,11,10,10,10]],
  ["bears_games_watched_1w","Bears games watched in the last week","mental","metric","games",1,"gte",7,"Every game played that week; bye weeks unscored.",
    [1,1,1,0,1,1,1,1,1,1,1,1]],
  // Social scored — 2 of 4 judged on track on Dec 20.
  ["solo_hangouts_4w","Solo friend hangouts in the last 4 weeks","social","metric","hangouts",2,"gte",28,"Solo 1-on-1 only; vacation-aware.",
    [2,2,1,1,2,1,1,1,1,1,1,1]],
  ["dates_4w","Dates in the last 4 weeks","social","metric","dates",3,"gte",28,"Date nights with Ash; vacation-aware.",
    [3,3,4,3,3,2,3,3,3,3,3,3]],
  ["lily_calls_14d","Calls with Lily in the last 14 days","social","metric","calls",1,"gte",14,"Strict trailing 14 days.",
    [1,1,1,1,1,1,1,1,1,1,1,1]],
  ["flowers_ash_4w","Flowers/snack/love letter for Ash in the last 4 weeks","social","metric","times",1,"gte",28,"Trailing 4-week sum vs 1.",
    [1,1,1,0,1,1,0,0,1,0,0,0]],
  ["poker_nights_4w","Poker nights in the last 4 weeks","social","metric","nights",2,"gte",28,"From Jan 7, 2027; vacation-aware.", []],
  ["parents_calls_4w","Calls with parents in the last 4 weeks","social","metric","calls",1,"gte",28,"From Jan 30, 2027; vacation-aware.", []],
  // Financial / Time
  ["pct_takehome_invested","% of take-home pay invested in joint brokerage","financial","metric","percent",null,null,30,"Not yet tracking; target unset.", []],
  ["screen_time_avg_1w","Avg daily screentime in the last week","time","metric","hours",2,"lte",7,"Avg daily total, Fri–Thu report; under 2h/day.",
    [2.6,2.5,2.8,2.4,2.5,2.3,2.6,2.4,2.5,2.4,2.5,2.4]],
  ["empty_sundays_4w","Empty Sundays in the last 4 weeks","time","metric","sundays",3,"gte",28,"Kept Sundays 10AM–4PM; from Jan 3, 2027.", []],
];

const WEEKLY: MetricStatus[] = S.map(
  ([metric_key,name,wealth,kind,unit,target_value,comparison,window_days,formula_text,values]) =>
    derive({ metric_key,name,wealth,kind,unit,target_value,comparison,
             window_days,aggregation:null,formula_text,in_paper:true,
             definition_version:1,last_event_at:null,due_date:null,
             history:hist(values) }),
);

// Doctor cadence rows (sample last-done dates): ordinary count metrics
// in Physical Wealth, in_paper=false — excluded from the printed
// paper only; they DO count in app tiles/achievement/pillar counts
// (the web UI is the complete view). Due = last event + window.
// History: count-in-window = 1 for every sample week (all three
// recorded visits are inside their windows throughout); eye exam has
// no record, so no history and no status — unscored.
function cadence(
  metric_key: string, name: string, window_days: number,
  last_event_at: string | null, due_date: string | null,
  status: MetricStatus["status"],
): MetricStatus {
  return {
    metric_key, name, wealth: "physical", kind: "metric", unit: "visits",
    target_value: 1, comparison: "gte", window_days,
    aggregation: "count",
    formula_text: `1 visit per ${window_days} days; app-only.`,
    in_paper: false, definition_version: 1,
    latest_week: null, latest_value: last_event_at ? 1 : null,
    last_event_at, due_date, status,
    history: last_event_at ? hist(WEEKS.map(() => 1)) : [],
  };
}

const CADENCE: MetricStatus[] = [
  cadence("dentist_cleaning", "Dentist cleaning", 182,
          "2026-07-08T09:00:00Z", "2027-01-06", "on_track"),
  cadence("annual_physical", "Annual physical", 365,
          "2026-11-17T10:00:00Z", "2027-11-17", "on_track"),
  cadence("dermatologist", "Dermatologist", 1095,
          "2024-03-12T11:00:00Z", "2027-03-12", "on_track"),
  cadence("eye_exam", "Eye exam", 365, null, null, null),
];

export const SAMPLE_METRICS: MetricStatus[] = [...WEEKLY, ...CADENCE];
