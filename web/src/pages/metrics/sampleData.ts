
// SAMPLE DATA — shaped exactly like the wealth API
// (GET /api/wealth/metrics -> MetricStatus[], plus history points from
// GET /api/wealth/metrics/{key}/history). Swap `fetchMetrics` in
// useMetrics.ts for real fetches when Lakebase is live; nothing else changes.
//
// RULE: sample data must be entirely invented — never mirror real
// values, real dates, or real history. Every number below is made
// up. (Standing rule, Dec 2026.)
//
// Fully generic invented persona: names, targets, and series are
// made up and describe nobody. Latest sample week: 9 weekly on
// track / 8 behind; app tiles add 3 on-track cadence rows
// (in_paper=false counts in the app) = 12 on track / 8 behind
// (+1 vs prior week).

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
  ["body_weight","Body weight","physical","goal","lbs",180,"lte",7,"Weekly average of logged weigh-ins.",
    [196.2,195.8,196.1,195.2,194.6,194.1,194.4,193.5,193.0,193.3,192.4,192.1]],
  ["resting_heart_rate","Resting heart rate","physical","goal","bpm",60,"lte",7,"Weekly average over days with data.",
    [68.4,68.1,67.8,68.0,67.5,67.7,67.3,67.4,67.1,67.3,66.8,66.5]],
  ["savings","Savings","financial","goal","USD",250000,"gte",7,"Weekly balance snapshot.",
    [171200,174800,169400,178100,182600,176300,186900,191200,188700,197500,201800,205400]],
  // Physical scored — 1 of 6 on track in latest sample week.
  ["weight_change_1w","Weight change in the last week","physical","metric","lbs",-0.5,"lte",7,"This week avg minus last week avg; + = gained.",
    [-0.5,0.3,-0.8,-1.1,-0.6,0.2,-0.4,-1.0,-0.4,0.5,-0.5,-0.3]],
  ["sleep_avg_1w","Avg sleep per night in the last week","physical","metric","hours",8,"gte",7,"Avg nightly asleep hours.",
    [7.1,7.3,7.0,7.4,7.2,7.5,7.3,7.6,7.2,7.4,7.3,7.2]],
  ["workouts_4w","Workouts in the last 4 weeks","physical","metric","sessions",12,"gte",28,"Trailing 4-week sum.",
    [9,9,8,9,8,7,8,8,7,7,7,7]],
  ["steps_avg_1w","Avg steps per day in the last week","physical","metric","steps",9000,"gte",7,"Weekly average daily steps.",
    [9100,8800,9400,8600,8200,8900,8400,8700,8100,8500,8300,8200]],
  ["meal_plan_days_1w","Meal-plan days in the last week","physical","metric","days",6,"gte",7,"Days following the meal plan.",
    [6,5,6,7,6,6,5,6,6,7,5,5]],
  ["vitamin_days_4w","Vitamin days in the last 4 weeks","physical","metric","days",20,"gte",28,"Distinct days vitamins were taken.",
    [22,23,24,24,25,24,24,25,24,24,24,24]],
  // Mental scored — 6 of 6 on track in latest sample week.
  ["journal_entries_4w","Journal entries in the last 4 weeks","mental","metric","entries",1,"gte",28,"Journal entries written.",
    [1,1,0,1,1,1,1,1,1,1,0,1]],
  ["language_practice_1w","Language practice days in the last week","mental","metric","days",5,"gte",7,"Days with a completed lesson.",
    [5,6,6,4,6,6,5,6,6,6,4,6]],
  ["reading_sessions_14d","Reading sessions in the last 14 days","mental","metric","sessions",2,"gte",14,"Reading sessions of 30+ minutes.",
    [2,2,3,2,2,3,2,2,3,2,2,2]],
  ["meditation_1w","Meditation sessions in the last week","mental","metric","sessions",3,"gte",7,"Meditation sessions.",
    [3,3,2,3,3,4,3,3,4,3,3,3]],
  ["sauna_sessions_4w","Sauna sessions in the last 4 weeks","mental","metric","sessions",8,"gte",28,"Sauna sessions.",
    [8,9,9,10,10,11,10,10,11,10,10,10]],
  ["games_watched_1w","Games watched in the last week","mental","metric","games",1,"gte",7,"Games watched.",
    [1,1,1,0,1,1,1,1,1,1,1,1]],
  // Social scored — 2 of 4 judged on track in latest sample week.
  ["friend_meetups_4w","Friend meetups in the last 4 weeks","social","metric","meetups",3,"gte",28,"One-on-one meetups with friends.",
    [2,2,1,1,2,1,1,1,1,1,1,1]],
  ["date_nights_4w","Date nights in the last 4 weeks","social","metric","dates",2,"gte",28,"Date nights.",
    [3,3,4,3,3,2,3,3,3,3,3,3]],
  ["family_calls_14d","Family calls in the last 14 days","social","metric","calls",1,"gte",14,"Calls with family.",
    [1,1,1,1,1,1,1,1,1,1,1,1]],
  ["kind_gestures_4w","Kind gestures in the last 4 weeks","social","metric","times",2,"gte",28,"Thoughtful gestures for others.",
    [1,1,1,0,1,1,0,0,1,0,0,0]],
  ["game_nights_4w","Game nights in the last 4 weeks","social","metric","nights",2,"gte",28,"Game nights with friends.", []],
  ["relative_calls_4w","Calls with relatives in the last 4 weeks","social","metric","calls",1,"gte",28,"Calls with relatives.", []],
  // Financial / Time
  ["savings_rate","% of income saved","financial","metric","percent",null,null,30,"Not yet tracking; target unset.", []],
  ["screen_time_avg_1w","Avg daily screentime in the last week","time","metric","hours",2.5,"lte",7,"Avg daily screen time.",
    [3.2,3.1,3.4,3.0,3.1,2.9,3.2,3.0,3.1,3.0,3.1,3.0]],
  ["rest_days_4w","Rest days in the last 4 weeks","time","metric","days",4,"gte",28,"Full rest days.", []],
];

const WEEKLY: MetricStatus[] = S.map(
  ([metric_key,name,wealth,kind,unit,target_value,comparison,window_days,formula_text,values]) =>
    derive({ metric_key,name,wealth,kind,unit,target_value,comparison,
             window_days,aggregation:null,formula_text,in_paper:true,
             definition_version:1,last_event_at:null,due_date:null,
             history:hist(values) }),
);

// Cadence rows (invented sample last-done dates): ordinary count metrics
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
          "2026-06-30T09:00:00Z", "2026-12-29", "on_track"),
  cadence("annual_physical", "Annual physical", 365,
          "2026-03-15T10:00:00Z", "2027-03-15", "on_track"),
  cadence("dermatologist", "Dermatologist", 1095,
          "2024-05-20T11:00:00Z", "2027-05-20", "on_track"),
  cadence("eye_exam", "Eye exam", 365, null, null, null),
];

export const SAMPLE_METRICS: MetricStatus[] = [...WEEKLY, ...CADENCE];
