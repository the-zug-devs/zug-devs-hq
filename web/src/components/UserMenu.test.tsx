import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import UserMenu, { parseAuthMe } from "./UserMenu";

describe("UserMenu", () => {
  it("shows avatar initials and name, menu closed by default", () => {
    render(<UserMenu />);
    const button = screen.getByRole("button", { name: /account menu for martin/i });
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByText("Martin")).toBeInTheDocument();
    expect(screen.getByText("MZ")).toBeInTheDocument();
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });

  it("opens on click with profile, settings and sign out items", () => {
    render(<UserMenu />);
    fireEvent.click(screen.getByRole("button", { name: /account menu/i }));
    expect(screen.getByRole("menu")).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: /profile/i })).toBeDisabled();
    expect(screen.getByRole("menuitem", { name: /settings/i })).toBeDisabled();
    // Dev/sample: sign out is an honest disabled state, not a dead link.
    expect(screen.getByRole("menuitem", { name: /sign out/i })).toBeDisabled();
  });

  it("closes on Escape and on outside click", () => {
    render(
      <div>
        <UserMenu />
        <p>elsewhere</p>
      </div>,
    );
    const button = screen.getByRole("button", { name: /account menu/i });
    fireEvent.click(button);
    fireEvent.keyDown(screen.getByRole("menu"), { key: "Escape" });
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();

    fireEvent.click(button);
    expect(screen.getByRole("menu")).toBeInTheDocument();
    fireEvent.mouseDown(screen.getByText("elsewhere"));
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });
});

describe("parseAuthMe", () => {
  it("extracts first name and initials from Easy Auth claims", () => {
    const payload = [
      {
        user_claims: [
          { typ: "name", val: "Martin Zugschwert-Dev" },
          { typ: "preferred_username", val: "someone@example.com" },
        ],
      },
    ];
    expect(parseAuthMe(payload)).toEqual({
      name: "Martin",
      initials: "MZ",
      signedIn: true,
    });
  });

  it("falls back to Martin but stays signed in without a name claim", () => {
    expect(parseAuthMe([{ user_claims: [] }])).toEqual({
      name: "Martin",
      initials: "MZ",
      signedIn: true,
    });
  });

  it("carries the picture claim as avatarUrl when present", () => {
    const payload = [{
      user_claims: [
        { typ: "name", val: "Martin Zugschwert-Dev" },
        { typ: "picture", val: "https://example.com/a.png" },
      ],
    }];
    expect(parseAuthMe(payload)?.avatarUrl).toBe("https://example.com/a.png");
  });

  it("returns null for empty or unexpected payloads", () => {
    expect(parseAuthMe([])).toBeNull();
    expect(parseAuthMe(null)).toBeNull();
    expect(parseAuthMe({})).toBeNull();
  });
});
