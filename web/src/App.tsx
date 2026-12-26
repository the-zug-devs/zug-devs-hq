import { ChartColumn, Dumbbell, Refrigerator } from "lucide-react";
import {
  Link,
  NavLink,
  Navigate,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import ErrorBoundary from "@/components/ErrorBoundary";
import ThemeToggle from "@/components/ThemeToggle";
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
    <div>
      <h2 className="text-xl font-semibold">Page not found</h2>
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
    <nav className="mt-4 flex gap-2" aria-label="Tools">
      {PAGES.map(({ to, label, icon: Icon }) => {
        const isActive = pathname === to || pathname.startsWith(`${to}/`);
        return (
          <Button key={to} asChild variant="ghost" size="sm">
            <NavLink
              to={to}
              className={
                isActive
                  ? "bg-primary text-primary-foreground shadow hover:bg-primary/90 hover:text-primary-foreground"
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

export default function App() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <header className="mb-6">
        <div className="flex items-start justify-between gap-4">
          <h1 className="text-3xl font-bold tracking-tight">Zug Devs HQ</h1>
          <ThemeToggle />
        </div>
        <ToolNav />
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
