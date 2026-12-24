import { useQuery } from "@tanstack/react-query";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

interface InventoryItem {
  name: string;
  quantity: number;
  unit: string;
  running_short: boolean;
}

interface Inventory {
  items: InventoryItem[];
  note: string;
}

async function fetchInventory(): Promise<Inventory> {
  const r = await fetch("/api/food/inventory");
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

export default function Food() {
  const { data: inventory, isPending, error } = useQuery({
    queryKey: ["food", "inventory"],
    queryFn: fetchInventory,
  });

  if (isPending) return <p className="text-muted-foreground">Loading inventory…</p>;
  if (error) return <p>Could not load inventory: {error.message}</p>;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Food inventory</CardTitle>
        <CardDescription>Counts and running-short warnings</CardDescription>
      </CardHeader>
      <CardContent>
        {inventory.items.length === 0 ? (
          <p className="text-sm text-muted-foreground">{inventory.note}</p>
        ) : (
          <ul className="space-y-1 text-sm">
            {inventory.items.map((item) => (
              <li key={item.name}>
                {item.name}: {item.quantity} {item.unit}
                {item.running_short && (
                  <strong className="ml-2">running short</strong>
                )}
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
