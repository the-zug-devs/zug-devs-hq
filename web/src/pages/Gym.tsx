import { useQuery } from "@tanstack/react-query";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

import type { components } from "@/lib/api-types";

type TodayBrief = components["schemas"]["TodayBrief"];

async function fetchToday(): Promise<TodayBrief> {
  const r = await fetch("/api/gym/today");
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

export default function Gym() {
  const { data: brief, isPending, error, refetch } = useQuery({
    queryKey: ["gym", "today"],
    queryFn: fetchToday,
  });

  if (isPending) return (
      <p className="text-muted-foreground" aria-live="polite">Loading today's brief…</p>
    );
  if (error) return (<p role="alert">Could not load today's brief: {error.message} <button type="button" className="underline" onClick={() => refetch()}>Retry</button></p>);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="capitalize">Today: {brief.workout} day</CardTitle>
        <CardDescription>
          Next in the Leg → Chest → Back rotation
        </CardDescription>
      </CardHeader>
      <CardContent>
        {brief.lifts.length === 0 ? (
          <p className="text-sm text-muted-foreground">{brief.note}</p>
        ) : (
          <ul className="space-y-1 text-sm">
            {brief.lifts.map((lift) => (
              <li key={lift.name}>
                {lift.name} — {lift.sets}×{lift.reps}
                {lift.target_weight != null && <> @ {lift.target_weight}</>}
                {lift.rack_height && <> (rack: {lift.rack_height})</>}
              </li>
            ))}
          </ul>
        )}
        <p className="mt-4 text-sm">Elliptical: {brief.elliptical_miles} {brief.elliptical_miles === 1 ? "mile" : "miles"}</p>
      </CardContent>
    </Card>
  );
}
