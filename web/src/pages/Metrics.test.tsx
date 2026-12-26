import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { renderWithQuery } from "@/test/helpers";
import Metrics from "./Metrics";

// Recharts needs layout APIs jsdom lacks; stub the chart primitives,
// page logic (tiles, chips, grouping) is what these tests cover.
vi.mock("recharts", () => {
  const Stub = ({ children }: { children?: React.ReactNode }) => (
    <div>{children}</div>
  );
  const Null = () => null;
  return {
    Area: Null, AreaChart: Stub, CartesianGrid: Null, Line: Null,
    LineChart: Stub, ReferenceLine: Null, Tooltip: Null,
    XAxis: Null, YAxis: Null, ResponsiveContainer: Stub,
  };
});

describe("Metrics page", () => {
  it("renders tiles: 12 on track, 8 behind, +1 week change (cadence counts)", async () => {
    renderWithQuery(<Metrics />, "/metrics");
    expect(await screen.findByText("The Daily Martin Metrics")).toBeInTheDocument();
    expect(screen.getAllByText("12").length).toBeGreaterThan(0);
    expect(screen.getAllByText("8").length).toBeGreaterThan(0);
    expect(screen.getByText("+1")).toBeInTheDocument();
  });

  it("shows goals with no verdict", async () => {
    renderWithQuery(<Metrics />, "/metrics");
    expect(await screen.findByText("237.8 lbs")).toBeInTheDocument();
    expect(screen.getByText(/\$784,763/)).toBeInTheDocument();
    expect(screen.getAllByText(/goal — no verdict/i)).toHaveLength(3);
  });

  it("groups scored metrics by pillar with binary chips and full window labels", async () => {
    renderWithQuery(<Metrics />, "/metrics");
    expect(await screen.findByText("Physical Wealth")).toBeInTheDocument();
    expect(screen.getByText("4/9 on track")).toBeInTheDocument(); // Physical incl. 3 cadence
    expect(screen.getByText("6/6 on track")).toBeInTheDocument();
    expect(screen.getByText("Weight change in the last week")).toBeInTheDocument();
    expect(screen.getByText(/current \+0\.4 lbs · target -1\.0 lbs/i)).toBeInTheDocument();
    expect(screen.getAllByText("On track").length).toBe(13); // 9 weekly + 3 cadence chips + tile label
    expect(screen.getAllByText("Behind").length).toBe(9); // 8 chips + tile label
    expect(screen.getAllByText("Not yet tracking").length).toBeGreaterThan(0);
  });

  it("shows doctor cadence rows in Physical, counted in app tiles/pillar", async () => {
    renderWithQuery(<Metrics />, "/metrics");
    expect(await screen.findByText("Dentist cleaning")).toBeInTheDocument();
    expect(screen.getByText(/last jul 8, 2026 · due in 24 days/i)).toBeInTheDocument();
    expect(screen.getByText("Annual physical")).toBeInTheDocument();
    expect(screen.getByText("Dermatologist")).toBeInTheDocument();
    expect(screen.getByText("Eye exam")).toBeInTheDocument();
    expect(screen.getByText("No record")).toBeInTheDocument();
    // in_paper=false excludes from print only: tiles 12/8, Physical
    // 4/9 (1 weekly + 3 cadence on track; eye exam unscored).
    expect(screen.getByText("4/9 on track")).toBeInTheDocument();
  });
});
