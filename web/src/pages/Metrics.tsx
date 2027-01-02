import { useMemo } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import Crest from "@/components/Crest";
import { ChartContainer } from "@/components/ui/chart";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { cn } from "@/lib/utils";
import type { MetricStatus } from "./metrics/sampleData";
import { sparklineDomain } from "./metrics/sparkline";
import { judgeStatus } from "./metrics/status";
import { useMetrics } from "./metrics/useMetrics";

const PILLARS = [
  ["physical", "Physical Wealth"],
  ["mental", "Mental Wealth"],
  ["time", "Time Wealth"],
  ["financial", "Financial Wealth"],
  ["social", "Social Wealth"],
] as const;

// Recharts tooltip chrome from theme tokens, readable in both modes.
const tooltipProps = {
  contentStyle: {
    backgroundColor: "var(--card)",
    border: "1px solid var(--border)",
    borderRadius: "0.625rem",
    boxShadow: "0 8px 24px color-mix(in srgb, var(--foreground) 18%, transparent)",
    fontSize: "0.8125rem",
    color: "var(--card-foreground)",
  },
  labelStyle: { color: "var(--card-foreground)" },
  itemStyle: { color: "var(--card-foreground)" },
  cursor: { stroke: "var(--border)" },
} as const;

function fmt(m: MetricStatus, v: number | null): string {
  if (v == null) return "—";
  if (m.unit === "USD") return `$${Math.round(v).toLocaleString()}`;
  if (m.unit === "steps") return Math.round(v).toLocaleString();
  if (m.metric_key === "sleep_avg_1w" || m.metric_key === "screen_time_avg_1w") {
    const mins = Math.round(v * 60);
    return `${Math.floor(mins / 60)}h${String(mins % 60).padStart(2, "0")}m`;
  }
  if (m.metric_key === "weight_change_1w")
    return `${v > 0 ? "+" : ""}${v.toFixed(1)} lbs`;
  const s = Number.isInteger(v) ? String(v) : v.toFixed(1);
  return m.unit === "percent" ? `${s}%` : `${s} ${m.unit}`;
}

function statusAt(m: MetricStatus, week: string): boolean | null {
  // in_paper excludes from the printed paper only; the app is the
  // complete view, so cadence rows count here like any metric.
  const p = m.history.find((h) => h.week_start === week);
  if (!p) return null;
  if (p.status !== undefined)
    return p.status === null ? null : p.status === "on_track";
  const status = judgeStatus(m.kind, m.target_value, m.comparison, p.value);
  return status === null ? null : status === "on_track";
}

function Sparkline({ m }: { m: MetricStatus }) {
  if (m.history.length < 2)
    return <span className="text-xs text-muted-foreground">{m.history.length === 1 ? "1 week so far" : "not yet tracking"}</span>;
  const color =
    m.status === "behind"
      ? "var(--negative)"
      : m.status === "on_track"
        ? "var(--positive)"
        : "var(--muted-foreground)";
  const last = m.history.length - 1;
  return (
    <LineChart width={104} height={34} data={m.history}>
      <YAxis hide domain={sparklineDomain(m)} />
      <Tooltip
        {...tooltipProps}
        labelFormatter={(_, payload) =>
          `Week of ${payload?.[0]?.payload?.week_start ?? ""}`}
        formatter={(v) => [fmt(m, Number(v)), m.name]}
      />
      <Line isAnimationActive={false} type="monotone" dataKey="value" stroke={color} strokeWidth={2}
        dot={(props: { cx?: number; cy?: number; index?: number }) =>
          props.index === last ? (
            <circle key="last" cx={props.cx} cy={props.cy} r={2.5} fill={color} />
          ) : (
            <g key={props.index} />
          )} />
      {m.kind === "metric" && m.target_value != null && (
        <ReferenceLine y={m.target_value} stroke="var(--muted-foreground)" strokeDasharray="3 3" />
      )}
    </LineChart>
  );
}

function Chip({ status, noRecord }: {
  status: MetricStatus["status"]; noRecord?: boolean;
}) {
  if (!status)
    return (
      <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full bg-muted px-2.5 py-1 text-xs font-medium text-muted-foreground">
        <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-muted-foreground/60" />
        {noRecord ? "No record" : "Not yet tracking"}
      </span>
    );
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold",
        status === "on_track"
          ? "bg-positive text-positive-foreground"
          : "bg-negative text-negative-foreground",
      )}
    >
      <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-current opacity-70" />
      {status === "on_track" ? "On track" : "Behind"}
    </span>
  );
}

// Cadence-style rows: long-window count metrics (doctor visits) render
// as due dates inside their pillar, not weekly current/target rows.
function isCadence(m: MetricStatus): boolean {
  return m.aggregation === "count" && (m.window_days ?? 0) > 28;
}

function cadenceText(m: MetricStatus, refWeek: string | null): string {
  if (!m.last_event_at || !m.due_date) return "No record yet";
  const last = new Date(m.last_event_at).toLocaleDateString("en-US", {
    month: "short", day: "numeric", year: "numeric", timeZone: "UTC",
  });
  const ref = refWeek ? new Date(`${refWeek}T00:00:00Z`) : new Date();
  const days = Math.round(
    (new Date(`${m.due_date}T00:00:00Z`).getTime() - ref.getTime()) / 864e5);
  const due = days >= 0 ? `due in ${days} days` : `overdue by ${-days} days`;
  return `Last ${last} · ${due}`;
}

function MetricRow({ m, refWeek }: { m: MetricStatus; refWeek: string | null }) {
  const cadence = isCadence(m);
  return (
    <div className="-mx-2 flex items-center gap-3 rounded-lg border-b border-border/70 px-2 py-3 transition-colors last:border-0 hover:bg-accent/40">
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium">{m.name}</p>
        <p className="mt-0.5 text-xs text-muted-foreground">
          {cadence
            ? cadenceText(m, refWeek)
            : <>Current {fmt(m, m.latest_value)} · Target {fmt(m, m.expected_target ?? m.target_value)}{m.expected_target != null && m.expected_target !== m.target_value && <>* (adj. from {fmt(m, m.target_value)})</>}</>}
        </p>
      </div>
      {!cadence && (
        <div className="hidden shrink-0 sm:block">
          <Sparkline m={m} />
        </div>
      )}
      <Chip status={m.status} noRecord={cadence && !m.last_event_at} />
    </div>
  );
}

function GoalCard({ m }: { m: MetricStatus }) {
  const cur = m.latest_value;
  const target = m.target_value ?? 0;
  const prev = m.history[m.history.length - 2]?.value;
  const change = prev == null || cur == null ? null : cur - prev;
  const toGo = cur == null ? null : Math.abs(target - cur);
  const pct =
    cur == null || cur === 0
      ? 0
      : m.comparison === "gte"
        ? Math.min(100, (cur / target) * 100)
        : Math.min(100, (target / cur) * 100);
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="font-display text-base">{m.name}</CardTitle>
        <CardDescription>Goal — no verdict</CardDescription>
      </CardHeader>
      <CardContent>
        <p className="font-display text-4xl font-bold tracking-tight">{cur == null ? "—" : fmt(m, cur)}</p>
        <p className="mt-1 text-sm text-muted-foreground">
          Target {fmt(m, target)}{toGo != null && <> · {fmt(m, toGo)} to go</>}
          {change != null && (
            <>
              {" "}· {change > 0 ? "+" : ""}
              {m.unit === "USD"
                ? `$${Math.round(change).toLocaleString()}`
                : change.toFixed(1)}{" "}
              since last week
            </>
          )}
        </p>
        <div className="mt-3 flex items-center gap-2">
          <div className="h-2 flex-1 rounded-full bg-progress-track" aria-hidden>
            <div className="h-2 rounded-full bg-accent-brass" style={{ width: `${pct}%` }} />
          </div>
          <span className="text-xs font-medium text-muted-foreground">{Math.round(pct)}%</span>
        </div>
        <div className="mt-2">
          <Sparkline m={m} />
        </div>
      </CardContent>
    </Card>
  );
}


// Minimal two-column sankey: left nodes flow to right nodes.
// (Recharts Sankey crashes under jsdom/ResponsiveContainer here.)
function FlowSankey({ nodes, links, unit }: {
  nodes: { name: string }[];
  links: { source: number; target: number; value: number }[];
  unit: string;
}) {
  const W = 520, H = 240, nodeW = 10, gap = 14;
  const left = [...new Set(links.map((l) => l.source))];
  const right = [...new Set(links.map((l) => l.target))];
  const total = links.reduce((a, l) => a + l.value, 0) || 1;
  const scale = (H - gap * Math.max(left.length, right.length)) / total;
  const pos = new Map<number, { x: number; y: number; h: number }>();
  const place = (ids: number[], x: number, key: "source" | "target") => {
    let y = 0;
    for (const id of ids) {
      const v = links.filter((l) => l[key] === id).reduce((a, l) => a + l.value, 0);
      const h = Math.max(2, v * scale);
      pos.set(id, { x, y, h });
      y += h + gap;
    }
  };
  place(left, 110, "source");
  place(right, W - 130, "target");
  const usedL = new Map<number, number>(), usedR = new Map<number, number>();
  const colors = ["var(--positive)", "var(--negative)", "var(--muted-foreground)", "var(--accent-brass)"];
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img"
      aria-label={links.map((l) => `${nodes[l.source].name} to ${nodes[l.target].name}: ${l.value}${unit}`).join("; ")}>
      {links.map((l, i) => {
        const a = pos.get(l.source)!, b = pos.get(l.target)!;
        const h = Math.max(1.5, l.value * scale);
        const y1 = a.y + (usedL.get(l.source) ?? 0);
        const y2 = b.y + (usedR.get(l.target) ?? 0);
        usedL.set(l.source, (usedL.get(l.source) ?? 0) + h);
        usedR.set(l.target, (usedR.get(l.target) ?? 0) + h);
        const x1 = a.x + nodeW, x2 = b.x, mx = (x1 + x2) / 2;
        return (
          <path key={i} fill={colors[l.target % colors.length]} fillOpacity={0.35}
            d={`M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2} L${x2},${y2 + h} C${mx},${y2 + h} ${mx},${y1 + h} ${x1},${y1 + h} Z`}>
            <title>{`${nodes[l.source].name} → ${nodes[l.target].name}: ${l.value}${unit}`}</title>
          </path>
        );
      })}
      {[...left, ...right].map((id) => {
        const n = pos.get(id)!;
        const isLeft = left.includes(id);
        return (
          <g key={id}>
            <rect x={n.x} y={n.y} width={nodeW} height={n.h} rx={2}
              fill={colors[id % colors.length]} />
            <text x={isLeft ? n.x - 6 : n.x + nodeW + 6} y={n.y + n.h / 2}
              textAnchor={isLeft ? "end" : "start"} dominantBaseline="middle"
              className="fill-foreground text-[11px]">
              {nodes[id].name.trim()}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

export default function Metrics() {
  const { data, isPending, error } = useMetrics();

  const metrics = data?.metrics;
  const overall = useMemo(() => {
    if (!metrics) return [];
    // Weeks derive from the data itself, so real API history with
    // different weeks charts correctly after the sample-data swap.
    const weeks = [...new Set(metrics.flatMap((m) => m.history.map((h) => h.week_start)))].sort();
    return weeks.map((week) => {
      const judged = metrics
        .map((m) => statusAt(m, week))
        .filter((s): s is boolean => s != null);
      const on = judged.filter(Boolean).length;
      return {
        week: week.slice(5),
        pct: judged.length ? Math.round((on / judged.length) * 100) : 0,
        on,
        judged: judged.length,
      };
    });
  }, [metrics]);

  if (isPending)
    return (
      <Card>
        <CardContent className="flex flex-col items-center py-10 text-center text-muted-foreground" aria-live="polite">
          <Crest className="mb-4 h-20 w-auto animate-pulse opacity-80" />
          Loading metrics…
        </CardContent>
      </Card>
    );
  if (error)
    return (
      <Card>
        <CardContent className="flex flex-col items-center py-10 text-center" role="alert">
          <Crest className="mb-4 h-20 w-auto opacity-80" />
          Could not load metrics: {error.message}
        </CardContent>
      </Card>
    );
  if (!metrics?.length)
    return (
      <Card>
        <CardContent className="flex flex-col items-center py-10 text-center text-muted-foreground">
          <Crest className="mb-4 h-20 w-auto opacity-80" />
          No metrics yet.
        </CardContent>
      </Card>
    );

  const scored = metrics.filter((m) => m.status != null);
  const onTrack = scored.filter((m) => m.status === "on_track").length;
  const behind = scored.length - onTrack;
  const weekChange =
    overall.length >= 2
      ? overall[overall.length - 1].on - overall[overall.length - 2].on
      : null;
  const latestWeek = metrics
    .map((m) => m.latest_week)
    .filter((w): w is string => w != null)
    .sort()
    .at(-1);
  const weekLabel = latestWeek
    ? new Date(`${latestWeek}T00:00:00Z`).toLocaleDateString("en-US", {
        month: "short", day: "numeric", year: "numeric", timeZone: "UTC",
      })
    : null;
  const goals = metrics.filter((m) => m.kind === "goal");
  // Status-transition sankey: judged status last history week -> this
  // week, from server-judged history points. Unscored is its own node.
  const transitionSankey = (() => {
    const weeks = [...new Set(metrics.flatMap((m) => m.history.map((h) => h.week_start)))].sort();
    if (weeks.length < 2) return null;
    const [prevWeek, thisWeek] = weeks.slice(-2);
    const label = (v: boolean | null) =>
      v === null ? "Unscored" : v ? "On track" : "Behind";
    const counts = new Map<string, number>();
    for (const m of metrics) {
      if (m.kind !== "metric") continue;
      const from = label(statusAt(m, prevWeek));
      const to = label(statusAt(m, thisWeek));
      counts.set(`${from}->${to}`, (counts.get(`${from}->${to}`) ?? 0) + 1);
    }
    const nodes = ["On track", "Behind", "Unscored", "On track ", "Behind ", "Unscored "]
      .map((name) => ({ name }));
    const idx = (side: number, name: string) =>
      side * 3 + ["On track", "Behind", "Unscored"].indexOf(name);
    const links = [...counts.entries()]
      .filter(([, v]) => v > 0)
      .map(([k, value]) => {
        const [from, to] = k.split("->");
        return { source: idx(0, from), target: idx(1, to), value };
      });
    return { nodes, links, prevWeek, thisWeek };
  })();

  // Time sankey: only measured flows out of the 168-hour week.
  // Sleep/screen from their avg metrics; the remainder is shown as
  // unaccounted rather than guessed into categories.
  const timeSankey = (() => {
    const sleep = metrics.find((m) => m.metric_key === "sleep_avg_1w")?.latest_value;
    const screen = metrics.find((m) => m.metric_key === "screen_time_avg_1w")?.latest_value;
    if (sleep == null && screen == null) return null;
    const sleepH = sleep != null ? sleep * 7 : 0;
    const screenH = screen != null ? screen * 7 : 0;
    const rest = Math.max(0, 168 - sleepH - screenH);
    const nodes = [{ name: "168 hours" }, { name: "Sleep" }, { name: "Screen" }, { name: "Everything else" }];
    const links = [
      ...(sleepH > 0 ? [{ source: 0, target: 1, value: Math.round(sleepH * 10) / 10 }] : []),
      ...(screenH > 0 ? [{ source: 0, target: 2, value: Math.round(screenH * 10) / 10 }] : []),
      { source: 0, target: 3, value: Math.round(rest * 10) / 10 },
    ];
    return { nodes, links };
  })();

  const trend = (key: string) =>
    metrics.find((m) => m.metric_key === key)?.history.slice(-12).map((h) => ({
      week: h.week_start.slice(5),
      value: h.value,
    })) ?? [];

  return (
    <div className="space-y-8">
      <div>
        <h2 className="font-display text-3xl font-bold tracking-tight">
          Wealth Metrics
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Weekly Wealth Check
          {weekLabel && <> · data through week of {weekLabel}</>}
          {data?.isSample && <> · sample data until Lakebase is live</>}
        </p>
      </div>

      <div className="grid grid-cols-3 gap-3 sm:gap-4">
        {[
          ["On track", String(onTrack), "text-positive", "bg-positive"],
          ["Behind", String(behind), "text-negative", "bg-negative"],
          [
            "Week change",
            weekChange == null
              ? "—"
              : `${weekChange > 0 ? "+" : ""}${weekChange}`,
            "text-accent-brass",
            "bg-accent-brass",
          ],
        ].map(([label, value, color, bar]) => (
          <Card key={label} className="relative overflow-hidden">
            <div aria-hidden className={`absolute inset-x-0 top-0 h-1 ${bar}`} />
            <CardContent className="px-2 py-5 text-center sm:py-6">
              <p className={`font-display text-4xl font-bold tracking-tight sm:text-5xl ${color}`}>
                {value}
              </p>
              <p className="mt-1.5 text-[10px] font-semibold tracking-[0.1em] whitespace-nowrap text-muted-foreground uppercase sm:text-xs sm:tracking-[0.14em]">
                {label}
              </p>
            </CardContent>
          </Card>
        ))}
      </div>

      <section aria-label="Goals">
        <h3 className="mb-3 font-display text-xl font-semibold">Goals</h3>
        <div className="grid gap-3 md:grid-cols-3">
          {goals.map((m) => (
            <GoalCard key={m.metric_key} m={m} />
          ))}
        </div>
      </section>

      <section aria-label="Achievement over time">
        <h3 className="mb-3 font-display text-xl font-semibold">Achievement over time</h3>
        <div className="grid gap-3 lg:grid-cols-3">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="font-display text-base">% on track by week</CardTitle>
              <CardDescription>Scored metrics only, binary status</CardDescription>
            </CardHeader>
            <CardContent>
              <ChartContainer config={{ pct: { label: "% on track", color: "var(--positive)" } }} className="h-52">
                <AreaChart data={overall}>
                  <CartesianGrid vertical={false} />
                  <XAxis dataKey="week" tickLine={false} axisLine={false} />
                  <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} tickLine={false} axisLine={false} width={40} />
                  <Tooltip {...tooltipProps} formatter={(v) => [`${v}%`, "On track"]} />
                  <Area isAnimationActive={false} type="monotone" dataKey="pct" stroke="var(--color-pct)" strokeWidth={2} fill="var(--color-pct)" fillOpacity="var(--chart-fill-opacity)" dot={{ r: 2.5 }} />
                </AreaChart>
              </ChartContainer>
            </CardContent>
          </Card>
          {(
            [
              ["net_worth", "Net worth trend", "var(--chart-1)", (v: number) => `$${Math.round(v / 1000)}k`],
              ["body_weight", "Body weight trend", "var(--chart-2)", (v: number) => `${v}`],
            ] as const
          ).map(([key, title, color, tick]) => (
            <Card key={key}>
              <CardHeader className="pb-2">
                <CardTitle className="font-display text-base">{title}</CardTitle>
                <CardDescription>Last 12 weeks</CardDescription>
              </CardHeader>
              <CardContent>
                <ChartContainer config={{ value: { label: title, color } }} className="h-52">
                  <LineChart data={trend(key)}>
                    <CartesianGrid vertical={false} />
                    <XAxis dataKey="week" tickLine={false} axisLine={false} />
                    <YAxis domain={["auto", "auto"]} tickFormatter={tick} tickLine={false} axisLine={false} width={44} />
                    <Tooltip {...tooltipProps} formatter={(v) => [
                      key === "net_worth"
                        ? `$${Math.round(Number(v)).toLocaleString()}`
                        : `${Number(v).toFixed(1)} lbs`,
                      title,
                    ]} />
                    {key === "body_weight" && (
                      <ReferenceLine y={metrics.find((m) => m.metric_key === key)?.target_value ?? undefined}
                        stroke="var(--muted-foreground)" strokeDasharray="3 3" />
                    )}
                    <Line isAnimationActive={false} type="monotone" dataKey="value" stroke="var(--color-value)" strokeWidth={2} dot={{ r: 2 }} />
                  </LineChart>
                </ChartContainer>
              </CardContent>
            </Card>
          ))}
        </div>
      </section>

      {(transitionSankey || timeSankey) && (
        <section aria-label="Flows">
          <h3 className="mb-3 font-display text-xl font-semibold">Flows</h3>
          <div className="grid gap-3 lg:grid-cols-2">
            {transitionSankey && (
              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="font-display text-base">Status transitions</CardTitle>
                  <CardDescription>
                    Week of {transitionSankey.prevWeek} → {transitionSankey.thisWeek}, scored metrics
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <FlowSankey nodes={transitionSankey.nodes} links={transitionSankey.links} unit=" metrics" />
                </CardContent>
              </Card>
            )}
            {timeSankey && (
              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="font-display text-base">Where the week goes</CardTitle>
                  <CardDescription>Measured flows only; remainder unaccounted, not guessed</CardDescription>
                </CardHeader>
                <CardContent>
                  <FlowSankey nodes={timeSankey.nodes} links={timeSankey.links} unit=" h" />
                </CardContent>
              </Card>
            )}
          </div>
        </section>
      )}

      {PILLARS.map(([key, label]) => {
        const rows = metrics.filter((m) => m.wealth === key && m.kind === "metric");
        if (!rows.length) return null;
        const judged = rows.filter((m) => m.status != null);
        const on = judged.filter((m) => m.status === "on_track").length;
        return (
          <section key={key} aria-label={label}>
            <div className="mb-1 flex items-baseline justify-between">
              <h3 className="font-display text-xl font-semibold">{label}</h3>
              <span className="rounded-full bg-secondary px-2.5 py-1 text-[11px] font-semibold tracking-[0.12em] text-muted-foreground uppercase">
                {judged.length ? `${on}/${judged.length} on track` : "not yet tracking"}
              </span>
            </div>
            <div className="mb-3 flex h-1.5 overflow-hidden rounded-full bg-progress-track" aria-hidden>
              <div className="h-full bg-positive"
                style={{ width: judged.length ? `${(on / judged.length) * 100}%` : "0%" }} />
              <div className="h-full bg-negative"
                style={{ width: judged.length ? `${((judged.length - on) / judged.length) * 100}%` : "0%" }} />
            </div>
            <Card>
              <CardContent className="py-1">
                {rows.map((m) => (
                  <MetricRow key={m.metric_key} m={m} refWeek={latestWeek ?? null} />
                ))}
              </CardContent>
            </Card>
          </section>
        );
      })}
    </div>
  );
}
