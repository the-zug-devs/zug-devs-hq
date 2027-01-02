import { ChevronDown, LogOut, Settings, UserRound } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";

export interface UserIdentity {
  /** Display name shown in the header and menu. */
  name: string;
  /** Avatar initials. */
  initials: string;
  /** True when the identity came from Easy Auth (/.auth/me). */
  signedIn: boolean;
  /** Avatar image URL (app_user.avatar_url / picture claim), if any. */
  avatarUrl?: string;
}

/** Dev/sample fallback. No email is ever hardcoded or displayed. */
export const FALLBACK_IDENTITY: UserIdentity = {
  name: "Alex",
  initials: "AE",
  signedIn: false,
};

interface AuthClaim {
  typ?: string;
  val?: string;
}

function initialsFor(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return FALLBACK_IDENTITY.initials;
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

/**
 * Parse an Azure Easy Auth /.auth/me payload:
 * [{ user_claims: [{ typ, val }, ...], ... }]. Returns null when the
 * payload carries no usable name (dev, signed out, unexpected shape).
 */
export function parseAuthMe(payload: unknown): UserIdentity | null {
  if (!Array.isArray(payload) || payload.length === 0) return null;
  const claims = (payload[0] as { user_claims?: AuthClaim[] })?.user_claims;
  if (!Array.isArray(claims)) return { ...FALLBACK_IDENTITY, signedIn: true };
  const byType = (types: string[]) =>
    claims.find((c) => c.typ && types.includes(c.typ) && c.val?.trim())?.val;
  const fullName = byType([
    "name",
    "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name",
  ]);
  if (!fullName) {
    // Signed in but no name claim: keep the fallback name, still
    // offer sign-out.
    return { ...FALLBACK_IDENTITY, signedIn: true };
  }
  const firstName = fullName.trim().split(/\s+/)[0];
  const avatarUrl = byType(["picture"]);
  return {
    name: firstName,
    initials: initialsFor(fullName),
    signedIn: true,
    ...(avatarUrl ? { avatarUrl } : {}),
  };
}

/** Parse GET /api/me: { name, email, avatar_url } from the principal. */
export function parseApiMe(payload: unknown): UserIdentity | null {
  const name = (payload as { name?: string } | null)?.name?.trim();
  if (!name) return null;
  const avatarUrl = (payload as { avatar_url?: string }).avatar_url;
  return {
    name: name.split(/\s+/)[0],
    initials: initialsFor(name),
    signedIn: true,
    ...(avatarUrl ? { avatarUrl } : {}),
  };
}

function Avatar({
  initials,
  avatarUrl,
  size = "md",
}: {
  initials: string;
  avatarUrl?: string;
  size?: "md" | "lg";
}) {
  const dims = size === "md" ? "h-8 w-8 text-xs" : "h-10 w-10 text-sm";
  if (avatarUrl) {
    return (
      <img
        src={avatarUrl}
        alt=""
        aria-hidden
        className={cn(
          "shrink-0 rounded-full object-cover ring-2 ring-accent-brass/60",
          dims,
        )}
      />
    );
  }
  return (
    <span
      aria-hidden
      className={cn(
        "flex shrink-0 items-center justify-center rounded-full bg-primary font-semibold text-primary-foreground ring-2 ring-accent-brass/60",
        dims,
      )}
    >
      {initials}
    </span>
  );
}

/**
 * Top-right user menu. Identity comes from Entra Easy Auth
 * (/.auth/me) in production; dev/sample falls back to a generic sample identity.
 * Profile/Settings are honest placeholders (disabled, "Soon") until
 * those pages exist; Sign out uses /.auth/logout when signed in.
 */
export default function UserMenu() {
  const [identity, setIdentity] = useState<UserIdentity>(FALLBACK_IDENTITY);
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // Easy Auth only exists behind ACA; skip the fetch in dev/tests so
    // there is no 404 noise and no interference with mocked fetches.
    if (!import.meta.env.PROD) return;
    let cancelled = false;
    fetch("/api/me", { headers: { Accept: "application/json" } })
      .then((r) => (r.ok ? r.json() : null))
      .then((payload) => {
        const parsed = parseApiMe(payload);
        if (!cancelled && parsed) setIdentity(parsed);
      })
      .catch(() => {
        // Keep the fallback identity; the menu still works.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: MouseEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    return () => document.removeEventListener("mousedown", onPointerDown);
  }, [open]);

  const closeAndRefocus = () => {
    setOpen(false);
    buttonRef.current?.focus();
  };

  const onMenuKeyDown = (event: React.KeyboardEvent) => {
    const items = Array.from(
      menuRef.current?.querySelectorAll<HTMLElement>(
        '[role="menuitem"]:not([aria-disabled="true"])',
      ) ?? [],
    );
    const index = items.indexOf(document.activeElement as HTMLElement);
    if (event.key === "Escape") {
      event.preventDefault();
      closeAndRefocus();
    } else if (event.key === "ArrowDown") {
      event.preventDefault();
      items[(index + 1) % items.length]?.focus();
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      items[(index - 1 + items.length) % items.length]?.focus();
    } else if (event.key === "Home") {
      event.preventDefault();
      items[0]?.focus();
    } else if (event.key === "End") {
      event.preventDefault();
      items[items.length - 1]?.focus();
    } else if (event.key === "Tab") {
      setOpen(false);
    }
  };

  const itemClass =
    "flex w-full items-center gap-2.5 rounded-md px-2.5 py-2 text-left text-sm text-foreground outline-none transition-colors hover:bg-accent hover:text-accent-foreground focus-visible:bg-accent focus-visible:text-accent-foreground";
  const disabledItemClass =
    "flex w-full cursor-not-allowed items-center gap-2.5 rounded-md px-2.5 py-2 text-left text-sm text-muted-foreground";

  return (
    <div ref={rootRef} className="relative">
      <button
        ref={buttonRef}
        type="button"
        onClick={() => setOpen((v) => !v)}
        onKeyDown={(event) => {
          if (event.key === "Escape" && open) closeAndRefocus();
        }}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Account menu for ${identity.name}`}
        className={cn(
          "flex items-center gap-2 rounded-full border border-border bg-card py-1 pr-2 pl-1 shadow-sm transition-colors",
          "hover:bg-accent hover:text-accent-foreground",
          "focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background focus-visible:outline-none",
          open && "bg-accent text-accent-foreground",
        )}
      >
        <Avatar initials={identity.initials} avatarUrl={identity.avatarUrl} />
        <span className="text-sm font-medium">{identity.name}</span>
        <ChevronDown
          aria-hidden
          className={cn("h-4 w-4 text-muted-foreground transition-transform", open && "rotate-180")}
        />
      </button>

      {open && (
        <div
          ref={menuRef}
          role="menu"
          aria-label="Account"
          onKeyDown={onMenuKeyDown}
          className="absolute top-full right-0 z-50 mt-2 w-60 rounded-xl border border-border bg-card p-1.5 text-card-foreground shadow-lg"
        >
          <div className="flex items-center gap-3 px-2.5 py-2">
            <Avatar initials={identity.initials} avatarUrl={identity.avatarUrl} size="lg" />
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold">{identity.name}</p>
              <p className="text-xs text-muted-foreground">
                {identity.signedIn ? "Signed in" : "Zug Devs HQ"}
              </p>
            </div>
          </div>
          <div className="mx-1 my-1.5 h-px bg-border" aria-hidden />
          <button type="button" role="menuitem" aria-disabled="true" disabled className={disabledItemClass}>
            <UserRound aria-hidden className="h-4 w-4" />
            Profile
            <span className="ml-auto rounded-full bg-muted px-1.5 py-0.5 text-[10px] font-medium tracking-wide uppercase">
              Soon
            </span>
          </button>
          <button type="button" role="menuitem" aria-disabled="true" disabled className={disabledItemClass}>
            <Settings aria-hidden className="h-4 w-4" />
            Settings
            <span className="ml-auto rounded-full bg-muted px-1.5 py-0.5 text-[10px] font-medium tracking-wide uppercase">
              Soon
            </span>
          </button>
          <div className="mx-1 my-1.5 h-px bg-border" aria-hidden />
          {identity.signedIn ? (
            <a role="menuitem" href="/.auth/logout" className={itemClass}>
              <LogOut aria-hidden className="h-4 w-4" />
              Sign out
            </a>
          ) : (
            <button
              type="button"
              role="menuitem"
              aria-disabled="true"
              disabled
              title="Available once deployed behind Entra sign-in"
              className={disabledItemClass}
            >
              <LogOut aria-hidden className="h-4 w-4" />
              Sign out
              <span className="ml-auto text-[10px] font-medium tracking-wide uppercase">
                Deployed only
              </span>
            </button>
          )}
        </div>
      )}
    </div>
  );
}
