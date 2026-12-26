import { useI18n } from "@/lib/i18n";
import type { LastPrint } from "@/lib/api";
import { OutcomeIcon, PrintFigures } from "@/components/PrintFigures";
import { TimelapseVideo } from "@/components/TimelapseVideo";
import { layersOf } from "@/lib/prints";

interface LastPrintCardProps {
  print: LastPrint;
}

/** The newest finished print, shown on the dashboard while it is idle. */
export function LastPrintCard({ print }: LastPrintCardProps) {
  const { t } = useI18n();

  return (
    <section
      aria-label={t("dashboard.lastPrint.title")}
      className="mt-6 rounded-lg border bg-card p-6"
    >
      <div className="mb-4 flex items-center gap-2">
        <OutcomeIcon outcome={print.outcome} />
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

      <PrintFigures figures={print} layers={layersOf(print)} />
      <TimelapseVideo key={print.timelapse} print={print} />
    </section>
  );
}
