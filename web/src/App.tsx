import { Dumbbell, Refrigerator } from "lucide-react";
import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { Button } from "@/components/ui/button";
import Food from "./pages/Food";
import Gym from "./pages/Gym";

const PAGES = [
  { to: "/gym", label: "Gym", icon: Dumbbell },
  { to: "/food", label: "Food", icon: Refrigerator },
];

export default function App() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <header className="mb-6">
        <h1 className="text-3xl font-bold tracking-tight">Zug Devs HQ</h1>
        <nav className="mt-4 flex gap-2">
          {PAGES.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to}>
              {({ isActive }) => (
                <Button variant={isActive ? "default" : "ghost"} size="sm">
                  <Icon />
                  {label}
                </Button>
              )}
            </NavLink>
          ))}
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Navigate to="/gym" replace />} />
          <Route path="/gym" element={<Gym />} />
          <Route path="/food" element={<Food />} />
        </Routes>
      </main>
    </div>
  );
}
