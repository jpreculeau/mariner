import { CheckCircle2, CircleSlash } from "lucide-react";
import { useI18n } from "@/lib/i18n";
import type { LastPrint, PrintTotals } from "@/lib/api";
import { cn } from "@/lib/utils";

/** A tick for a print that completed; the word beside it says the rest. */
export function OutcomeIcon({ outcome }: { outcome: LastPrint["outcome"] }) {
  const completed = outcome === "completed";
  const Icon = completed ? CheckCircle2 : CircleSlash;
  return (
    <Icon
      className={cn(
        "h-5 w-5 shrink-0",
        completed ? "text-success" : "text-muted-foreground",
      )}
      aria-hidden
    />
  );
}

interface PrintFiguresProps {
  /** Of one print, or of several added up: null is left out. */
  figures: Pick<
    PrintTotals,
    | "duration_secs"
    | "resin_volume_ml"
    | "resin_weight_g"
    | "resin_cost"
    | "resin_currency"
  > &
    Partial<Pick<LastPrint, "temperature" | "resin_name">>;
  layers?: string;
  /** One under the other; on a line, for a list of many; or in tiles, for
   * what they add up to. */
  as?: "rows" | "line" | "tiles";
}

/** How long, how many layers, how much resin, at what cost, and how warm. */
export function PrintFigures({
  figures,
  layers,
  as = "rows",
}: PrintFiguresProps) {
  const { t, duration, number, money } = useI18n();

  const stats: { label: string; value: string }[] = [];
  if (figures.duration_secs !== null) {
    stats.push({
      label: t("lastPrint.duration"),
      value: duration(figures.duration_secs),
    });
  }
  if (layers !== undefined) {
    stats.push({ label: t("lastPrint.layers"), value: layers });
  }
  if (figures.resin_name) {
    stats.push({ label: t("lastPrint.resin"), value: figures.resin_name });
  }
  if (figures.resin_volume_ml !== null) {
    stats.push({
      label: t("lastPrint.volume"),
      value: `${number(figures.resin_volume_ml, 1)}\u00a0ml`,
    });
  }
  if (figures.resin_weight_g !== null) {
    stats.push({
      label: t("lastPrint.weight"),
      value: `${number(figures.resin_weight_g, 1)}\u00a0g`,
    });
  }
  if (figures.resin_cost !== null) {
    stats.push({
      label: t("lastPrint.cost"),
      // The money comes from the configured place; without it, a number.
      value: figures.resin_currency
        ? money(figures.resin_cost, figures.resin_currency)
        : number(figures.resin_cost, 2),
    });
  }
  if (figures.temperature) {
    const { low, high, unit } = figures.temperature;
    stats.push({
      label: t("lastPrint.temperature"),
      value:
        low === high
          ? `${number(low, 1)}\u00a0${unit}`
          : t("lastPrint.temperature.range", {
              low: number(low, 1),
              high: `${number(high, 1)}\u00a0${unit}`,
            }),
    });
  }
  if (stats.length === 0) return null;

  if (as === "tiles") {
    return (
      <dl className="mt-3 grid grid-cols-[repeat(auto-fill,minmax(max(min(100%,calc(7.5rem*var(--letters))),calc((100%-2.25rem)/4)),1fr))] gap-3">
        {stats.map((stat) => (
          <div
            key={stat.label}
            className="flex flex-col-reverse justify-end rounded-md bg-card p-4"
          >
            <dt className="text-sm text-muted-foreground">{stat.label}</dt>
            <dd className="figures text-2xl [overflow-wrap:anywhere]">
              {stat.value}
            </dd>
          </div>
        ))}
      </dl>
    );
  }
  if (as === "line") {
    return (
      <dl className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm">
        {stats.map((stat) => (
          <div key={stat.label} className="flex flex-wrap gap-x-1.5">
            <dt className="text-muted-foreground">{stat.label}</dt>
            <dd className="min-w-0 font-medium tabular-nums [overflow-wrap:anywhere]">
              {stat.value}
            </dd>
          </div>
        ))}
      </dl>
    );
  }
  return (
    <dl className="mt-3 divide-y">
      {stats.map((stat) => (
        <div
          key={stat.label}
          className="flex items-baseline justify-between gap-4 py-2.5 last:pb-0"
        >
          <dt className="text-muted-foreground">{stat.label}</dt>
          <dd className="min-w-0 text-right font-semibold tabular-nums [overflow-wrap:anywhere]">
            {stat.value}
          </dd>
        </div>
      ))}
    </dl>
  );
}
