import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { mockFetchJson, renderWithQuery } from "@/test/helpers";
import App from "./App";

const BRIEF = {
  workout: "leg",
  lifts: [],
  elliptical_miles: 1.0,
  note: "Stub note.",
};

describe("App shell", () => {
  it("renders the title and tool nav", async () => {
    mockFetchJson(BRIEF);
    renderWithQuery(<App />, "/gym");
    expect(
      screen.getByRole("heading", { name: /zug devs hq/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /gym/i })).toHaveAttribute(
      "href",
      "/gym",
    );
    expect(screen.getByRole("link", { name: /food/i })).toHaveAttribute(
      "href",
      "/food",
    );
    expect(await screen.findByText(/today: leg day/i)).toBeInTheDocument();
  });

  it("redirects home to the gym page", async () => {
    mockFetchJson(BRIEF);
    renderWithQuery(<App />, "/");
    expect(await screen.findByText(/today: leg day/i)).toBeInTheDocument();
  });

  it("shows a 404 page for unknown routes", () => {
    mockFetchJson(BRIEF);
    renderWithQuery(<App />, "/no-such-tool");
    expect(
      screen.getByRole("heading", { name: /page not found/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /back to the gym page/i }),
    ).toHaveAttribute("href", "/gym");
  });
});
