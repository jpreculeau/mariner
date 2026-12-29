import { Droplets, RotateCw } from "lucide-react";
import { OutcomeIcon, PrintFigures } from "@/components/PrintFigures";
import { Thumbnail } from "@/components/Thumbnail";
import { TimelapseVideo } from "@/components/TimelapseVideo";
import { Button } from "@/components/ui/button";
import type { FileEntry, LastPrint } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { layersOf } from "@/lib/prints";

interface LastPrintCardProps {
  print: LastPrint;
  /** It has just ended: what came of it is shown large, with this to print
   * the same file again. */
  onAgain?: (file: FileEntry) => void;
  /** To have the resin drip off it, where the plate can be moved. */
  onDrip?: () => void;
}

/** The newest finished print, shown on the dashboard while it is idle. */
export function LastPrintCard({ print, onAgain, onDrip }: LastPrintCardProps) {
  const { t, lang, clock, moment } = useI18n();
  const justEnded = onAgain !== undefined;
  const file = {
    filename: print.filename.replace(/^.*\//, ""),
    path: print.filename,
    can_be_printed: true,
    last_modified: print.end_time,
  };

  const figures = (
    <PrintFigures figures={print} layers={layersOf(print, lang)} />
  );

  if (justEnded) {
    return (
      <section
        aria-label={t("dashboard.lastPrint.title")}
        className="card card-lit p-4.5 text-center"
      >
        {!print.file_gone && (
          <Thumbnail
            file={file}
            large
            className="mb-4 h-[min(26vh,17rem)] w-full rounded-none bg-transparent"
          />
        )}
        <h2 className="flex items-center justify-center gap-2 text-2xl">
          <OutcomeIcon outcome={print.outcome} />
          {t(`lastPrint.over.${print.outcome}`)}
        </h2>
        <p className="mt-1">
          {t("lastPrint.endedAt", { time: clock(print.end_time) })}
        </p>
        <p className="text-muted-foreground [overflow-wrap:anywhere]">
          {print.filename}
        </p>
        {!print.file_gone && (
          <Button
            size="lg"
            className="mt-5 w-full"
            onClick={() => onAgain(file)}
          >
            <RotateCw aria-hidden />
            {t("lastPrint.again")}
          </Button>
        )}
        {onDrip && (
          <Button
            variant="secondary"
            size="lg"
            className="mt-3 w-full"
            onClick={onDrip}
          >
            <Droplets aria-hidden />
            {t("plate.drip")}
          </Button>
        )}
        <div className="mt-4 text-left">{figures}</div>
        <TimelapseVideo key={print.timelapse} print={print} />
      </section>
    );
  }
  return (
    <section aria-label={t("dashboard.lastPrint.title")} className="card p-4.5">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <OutcomeIcon outcome={print.outcome} />
        <h2 className="text-lg">{t("dashboard.lastPrint.title")}</h2>
        <span className="text-sm text-muted-foreground">
          {t(`lastPrint.${print.outcome}`)} · {moment(print.end_time)}
        </span>
      </div>
      <p className="[overflow-wrap:anywhere]">{print.filename}</p>
      {figures}
      <TimelapseVideo key={print.timelapse} print={print} />
    </section>
  );
}
