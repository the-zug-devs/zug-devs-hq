import * as React from "react";
import { ResponsiveContainer } from "recharts";

import { cn } from "@/lib/utils";

/**
 * Minimal shadcn/ui-style chart container: themes Recharts output with
 * the app's CSS variables so charts match the shell. Extend with
 * ChartTooltip / ChartLegend from shadcn when a page needs them.
 */
export type ChartConfig = Record<
  string,
  { label: string; color?: string }
>;

const ChartContainer = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement> & { config: ChartConfig }
>(({ className, config, children, ...props }, ref) => {
  const style = Object.fromEntries(
    Object.entries(config)
      .filter(([, v]) => v.color)
      .map(([key, v]) => [`--color-${key}`, v.color]),
  ) as React.CSSProperties;
  return (
    <div
      ref={ref}
      data-chart
      style={style}
      className={cn(
        "[&_.recharts-cartesian-axis-tick_text]:fill-muted-foreground [&_.recharts-cartesian-grid_line]:stroke-border/50 text-xs",
        className,
      )}
      {...props}
    >
      <ResponsiveContainer width="100%" height="100%">
        {children as React.ReactElement}
      </ResponsiveContainer>
    </div>
  );
});
ChartContainer.displayName = "ChartContainer";

export { ChartContainer };
