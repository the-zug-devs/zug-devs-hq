/**
 * Light/dark theme handling.
 *
 * Default: follow the operating system (`prefers-color-scheme`).
 * A manual toggle stores an explicit choice in localStorage, which
 * then wins over the system preference until changed again.
 *
 * The initial class is applied pre-paint by the inline script in
 * index.html (same storage key and resolution rule) so there is no
 * flash of the wrong theme on load. Keep the two in sync.
 */

export type Theme = "light" | "dark";

export const THEME_STORAGE_KEY = "zug-devs-theme";

export function isTheme(value: unknown): value is Theme {
  return value === "light" || value === "dark";
}

/** Stored choice wins; otherwise the system preference decides. */
export function resolveTheme(
  stored: string | null,
  systemPrefersDark: boolean,
): Theme {
  if (isTheme(stored)) return stored;
  return systemPrefersDark ? "dark" : "light";
}

export function systemPrefersDark(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-color-scheme: dark)").matches
  );
}

export function storedTheme(): Theme | null {
  try {
    const value = window.localStorage.getItem(THEME_STORAGE_KEY);
    return isTheme(value) ? value : null;
  } catch {
    return null;
  }
}

/** The theme currently in effect (what the pre-paint script applied). */
export function currentTheme(): Theme {
  if (typeof document !== "undefined" && document.documentElement) {
    return document.documentElement.classList.contains("dark")
      ? "dark"
      : "light";
  }
  return resolveTheme(null, systemPrefersDark());
}

export function applyTheme(theme: Theme): void {
  document.documentElement.classList.toggle("dark", theme === "dark");
  document.documentElement.style.colorScheme = theme;
}

/** Apply and persist an explicit user choice. */
export function setTheme(theme: Theme): void {
  applyTheme(theme);
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // Storage unavailable (private mode etc.) — theme still applies
    // for this session.
  }
}
