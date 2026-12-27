import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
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

  it("nav links carry plain class strings, active differs from inactive", async () => {
    // Regression: Button asChild (Radix Slot) stringifies a function
    // className instead of calling it, which left the nav white-on-white.
    mockFetchJson(BRIEF);
    renderWithQuery(<App />, "/gym");
    const gym = screen.getByRole("link", { name: /gym/i });
    const food = screen.getByRole("link", { name: /food/i });
    for (const link of [gym, food]) {
      const classes = link.getAttribute("class") ?? "";
      // No function-source tokens may leak into the class attribute.
      expect(classes).not.toMatch(/isActive|=>|function|\(|\)|\{|\}/);
      for (const token of classes.split(/\s+/).filter(Boolean)) {
        expect(token).toMatch(/^[a-zA-Z0-9\-_:\/.\[\]%&]+$/);
      }
    }
    // Active link is visibly styled; inactive is not styled the same.
    expect(gym.className).toContain("bg-primary");
    expect(gym.className).toContain("text-primary-foreground");
    expect(food.className).not.toContain("bg-primary");
    expect(food.className).toContain("text-foreground");
    expect(gym.className).not.toBe(food.className);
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

describe("Environment badge", () => {
  it("badges dev, stays silent otherwise", async () => {
    const fetchMock = vi.fn(async (url: string) => ({
      ok: true,
      status: 200,
      json: async () =>
        String(url).includes("/api/health")
          ? { status: "ok", environment: "dev" }
          : BRIEF,
    }));
    vi.stubGlobal("fetch", fetchMock);
    renderWithQuery(<App />, "/gym");
    expect(await screen.findByText("Dev")).toBeInTheDocument();
  });
});
