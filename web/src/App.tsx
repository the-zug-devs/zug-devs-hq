import { useEffect, useState } from "react";
import { ChartColumn, Dumbbell, Refrigerator } from "lucide-react";
import {
  Link,
  NavLink,
  Navigate,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import Crest from "@/components/Crest";
import ErrorBoundary from "@/components/ErrorBoundary";
import ThemeToggle from "@/components/ThemeToggle";
import UserMenu from "@/components/UserMenu";
import { Button } from "@/components/ui/button";
import Food from "./pages/Food";
import Gym from "./pages/Gym";
import Metrics from "./pages/Metrics";

const PAGES = [
  { to: "/gym", label: "Gym", icon: Dumbbell },
  { to: "/food", label: "Food", icon: Refrigerator },
  { to: "/metrics", label: "Metrics", icon: ChartColumn },
];

function NotFound() {
  return (
    <div className="flex flex-col items-start">
      <Crest className="mb-4 h-20 w-auto opacity-90" />
      <h2 className="font-display text-xl font-semibold">Page not found</h2>
      <p className="mt-2 text-sm text-muted-foreground">
        That tool does not exist yet.{" "}
        <Link to="/gym" className="underline">
          Back to the gym page
        </Link>
        .
      </p>
    </div>
  );
}

function ToolNav() {
  // Compute active state ourselves and pass plain string classNames.
  // Button asChild (Radix Slot) merges className by string concatenation,
  // so NavLink's function className would be stringified into the DOM
  // class attribute instead of being called — breaking the active styles
  // and leaving the nav invisible (white-on-white).
  const { pathname } = useLocation();
  return (
    <nav
      className="mt-4 flex w-fit gap-1 rounded-full border border-border bg-secondary/60 p-1"
      aria-label="Tools"
    >
      {PAGES.map(({ to, label, icon: Icon }) => {
        const isActive = pathname === to || pathname.startsWith(`${to}/`);
        return (
          <Button
            key={to}
            asChild
            variant="ghost"
            size="sm"
            className="rounded-full px-3.5"
          >
            <NavLink
              to={to}
              aria-current={isActive ? "page" : undefined}
              className={
                isActive
                  ? "bg-primary text-primary-foreground shadow-sm hover:bg-primary/90 hover:text-primary-foreground"
                  : "text-foreground"
              }
            >
              <Icon />
              {label}
            </NavLink>
          </Button>
        );
      })}
    </nav>
  );
}

function EnvironmentBadge() {
  // Dev is a show-off environment with sample data; badge it so it
  // is never mistaken for prod. Anything but an explicit "dev"
  // from /api/health renders nothing.
  const [environment, setEnvironment] = useState<string | null>(null);
  useEffect(() => {
    let cancelled = false;
    fetch("/api/health")
      .then((r) => (r.ok ? r.json() : null))
      .then((body) => {
        if (!cancelled) setEnvironment(body?.environment ?? null);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);
  if (environment !== "dev") return null;
  return (
    <span className="rounded-full border border-accent-brass/70 px-2 py-0.5 text-[10px] font-bold tracking-[0.14em] text-accent-brass uppercase">
      Dev
    </span>
  );
}

export default function App() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6 sm:py-8">
      <header className="mb-7">
        <div className="flex items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-2.5 sm:gap-3">
            <Crest className="h-14 w-auto shrink-0 sm:h-[72px]" />
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h1 className="font-display text-[22px] font-bold whitespace-nowrap tracking-tight sm:text-3xl">
                  Zug Devs HQ
                </h1>
                <EnvironmentBadge />
              </div>
              <p className="hidden text-xs font-medium tracking-[0.14em] text-muted-foreground uppercase sm:block">
                Five kinds of wealth
              </p>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            <ThemeToggle />
            <UserMenu />
          </div>
        </div>
        <ToolNav />
        <div className="mt-5 h-px w-full bg-accent-brass/70" aria-hidden />
      </header>
      <main>
        <ErrorBoundary>
          <Routes>
            <Route path="/" element={<Navigate to="/gym" replace />} />
            <Route path="/gym" element={<Gym />} />
            <Route path="/food" element={<Food />} />
            <Route path="/metrics" element={<Metrics />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </ErrorBoundary>
      </main>
    </div>
  );
}
