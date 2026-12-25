import { Dumbbell, Refrigerator } from "lucide-react";
import { Link, NavLink, Navigate, Route, Routes } from "react-router-dom";
import ErrorBoundary from "@/components/ErrorBoundary";
import { Button } from "@/components/ui/button";
import Food from "./pages/Food";
import Gym from "./pages/Gym";

const PAGES = [
  { to: "/gym", label: "Gym", icon: Dumbbell },
  { to: "/food", label: "Food", icon: Refrigerator },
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

export default function App() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <header className="mb-6">
        <h1 className="text-3xl font-bold tracking-tight">Zug Devs HQ</h1>
        <nav className="mt-4 flex gap-2" aria-label="Tools">
          {PAGES.map(({ to, label, icon: Icon }) => (
            <Button key={to} asChild variant="ghost" size="sm">
              <NavLink
                to={to}
                className={({ isActive }) =>
                  isActive
                    ? "bg-primary text-primary-foreground shadow hover:bg-primary/90"
                    : undefined
                }
              >
                <Icon />
                {label}
              </NavLink>
            </Button>
          ))}
        </nav>
      </header>
      <main>
        <ErrorBoundary>
          <Routes>
            <Route path="/" element={<Navigate to="/gym" replace />} />
            <Route path="/gym" element={<Gym />} />
            <Route path="/food" element={<Food />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </ErrorBoundary>
      </main>
    </div>
  );
}
