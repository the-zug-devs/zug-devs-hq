import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { mockFetchJson, mockFetchPending, renderWithQuery } from "@/test/helpers";
import Gym from "./Gym";

describe("Gym page", () => {
  it("shows loading state while the brief loads", () => {
    mockFetchPending();
    renderWithQuery(<Gym />, "/gym");
    expect(screen.getByText(/loading today's brief/i)).toBeInTheDocument();
  });

  it("shows an alert when the brief fails to load", async () => {
    mockFetchJson({}, false, 500);
    renderWithQuery(<Gym />, "/gym");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/could not load today's brief: http 500/i);
  });

  it("shows the note when there are no lifts yet", async () => {
    mockFetchJson({
      workout: "leg",
      lifts: [],
      elliptical_miles: 1.0,
      note: "Stub: rotation and targets land with the gym schema.",
    });
    renderWithQuery(<Gym />, "/gym");
    expect(await screen.findByText(/today: leg day/i)).toBeInTheDocument();
    expect(screen.getByText(/stub: rotation/i)).toBeInTheDocument();
    expect(screen.getByText(/elliptical: 1 mile/i)).toBeInTheDocument();
  });

  it("renders lifts with targets and rack heights", async () => {
    mockFetchJson({
      workout: "chest",
      lifts: [
        {
          name: "Bench press",
          target_weight: 185,
          sets: 3,
          reps: 5,
          rack_height: "safeties 13, cups 23",
        },
        { name: "Overhead press", target_weight: null, sets: 3, reps: 8, rack_height: null },
      ],
      elliptical_miles: 1.0,
      note: "",
    });
    renderWithQuery(<Gym />, "/gym");
    expect(await screen.findByText(/today: chest day/i)).toBeInTheDocument();
    expect(screen.getByText(/bench press — 3×5 @ 185 \(rack: safeties 13, cups 23\)/i)).toBeInTheDocument();
    expect(screen.getByText(/overhead press — 3×8/i)).toBeInTheDocument();
  });
});
