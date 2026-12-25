import { CheckCircle2, CircleSlash } from "lucide-react";
import { useI18n } from "@/lib/i18n";
import type { LastPrint } from "@/lib/api";

interface LastPrintCardProps {
  print: LastPrint;
}

/** The newest finished print, shown on the dashboard while it is idle. */
export function LastPrintCard({ print }: LastPrintCardProps) {
  const { t, duration, number, money } = useI18n();
  const completed = print.outcome === "completed";
  const Icon = completed ? CheckCircle2 : CircleSlash;

  const stats: { label: string; value: string }[] = [];
  if (print.duration_secs !== null) {
    stats.push({
      label: t("lastPrint.duration"),
      value: duration(print.duration_secs),
    });
  }
  // The layers last seen say nothing of a print that went on unwatched.
  if (print.outcome !== "unknown") {
    stats.push({
      label: t("lastPrint.layers"),
      value: `${print.layers_printed} / ${print.layer_count}`,
    });
  }
  if (print.resin_volume_ml !== null) {
    stats.push({
      label: t("lastPrint.volume"),
      value: `${number(print.resin_volume_ml, 1)}\u00a0ml`,
    });
  }
  if (print.resin_weight_g !== null) {
    stats.push({
      label: t("lastPrint.weight"),
      value: `${number(print.resin_weight_g, 1)}\u00a0g`,
    });
  }
  if (print.resin_cost !== null) {
    stats.push({
      label: t("lastPrint.cost"),
      // The money comes from the configured place; without it, a number.
      value: print.resin_currency
        ? money(print.resin_cost, print.resin_currency)
        : number(print.resin_cost, 2),
    });
  }

  return (
    <section
      aria-label={t("dashboard.lastPrint.title")}
      className="mt-6 rounded-lg border bg-card p-6"
    >
      <div className="mb-4 flex items-center gap-2">
        <Icon
          className={
            completed ? "h-5 w-5 text-success" : "h-5 w-5 text-muted-foreground"
          }
          aria-hidden
        />
        <h2 className="text-base font-semibold">
          {t("dashboard.lastPrint.title")}
        </h2>
        <span className="text-sm text-muted-foreground">
          {t(`lastPrint.${print.outcome}`)}
        </span>
      </div>

      <p className="break-all font-mono text-sm text-muted-foreground">
        {print.filename}
      </p>

      {stats.length > 0 && (
        <dl className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
          {stats.map((stat) => (
            <div
              key={stat.label}
              className="rounded-md border bg-card p-3 text-center"
            >
              <dt className="text-xs text-muted-foreground">{stat.label}</dt>
              <dd className="font-mono text-lg font-semibold">{stat.value}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}
