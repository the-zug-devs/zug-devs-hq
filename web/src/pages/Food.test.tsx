import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { mockFetchJson, mockFetchPending, renderWithQuery } from "@/test/helpers";
import Food from "./Food";

describe("Food page", () => {
  it("shows loading state while inventory loads", () => {
    mockFetchPending();
    renderWithQuery(<Food />, "/food");
    expect(screen.getByText(/loading inventory/i)).toBeInTheDocument();
  });

  it("shows an alert when inventory fails to load", async () => {
    mockFetchJson({}, false, 503);
    renderWithQuery(<Food />, "/food");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/could not load inventory: http 503/i);
  });

  it("shows the note when inventory is empty", async () => {
    mockFetchJson({
      items: [],
      note: "Stub: counts land with the food schema and first opening count.",
    });
    renderWithQuery(<Food />, "/food");
    expect(await screen.findByText("Food inventory")).toBeInTheDocument();
    expect(screen.getByText(/stub: counts land/i)).toBeInTheDocument();
  });

  it("renders items and flags running-short ones", async () => {
    mockFetchJson({
      items: [
        { name: "eggs", quantity: 12, unit: "count", running_short: false },
        { name: "oats", quantity: 1, unit: "bag", running_short: true },
      ],
      note: "",
    });
    renderWithQuery(<Food />, "/food");
    expect(await screen.findByText(/eggs: 12 count/i)).toBeInTheDocument();
    expect(screen.getByText(/oats: 1 bag/i)).toBeInTheDocument();
    expect(screen.getByText(/running short/i)).toBeInTheDocument();
  });
});
