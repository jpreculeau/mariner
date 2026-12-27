import { RotateCw } from "lucide-react";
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
}

/** The newest finished print, shown on the dashboard while it is idle. */
export function LastPrintCard({ print, onAgain }: LastPrintCardProps) {
  const { t, clock } = useI18n();
  const justEnded = onAgain !== undefined;
  const file = {
    filename: print.filename.replace(/^.*\//, ""),
    path: print.filename,
    can_be_printed: true,
    last_modified: print.end_time,
  };
  const outcome = t(`lastPrint.${print.outcome}`);

  return (
    <section
      aria-label={t("dashboard.lastPrint.title")}
      className="rounded-lg border bg-card p-5"
    >
      <div className="mb-3 flex items-center gap-2">
        <OutcomeIcon outcome={print.outcome} />
        <h2
          className={
            justEnded ? "text-xl font-bold" : "text-base font-semibold"
          }
        >
          {t(
            justEnded
              ? `lastPrint.over.${print.outcome}`
              : "dashboard.lastPrint.title",
          )}
        </h2>
        {!justEnded && (
          <span className="text-sm text-muted-foreground">{outcome}</span>
        )}
      </div>

      {justEnded && (
        <p className="mb-3 text-base">
          {t("lastPrint.endedAt", { time: clock(print.end_time) })}
        </p>
      )}
      {justEnded && !print.file_gone && (
        <Thumbnail file={file} className="mb-3 h-[min(24vh,16rem)] w-full" />
      )}
      <p className="break-all font-mono text-sm text-muted-foreground">
        {print.filename}
      </p>

      <PrintFigures figures={print} layers={layersOf(print)} />
      {justEnded && !print.file_gone && (
        <>
          <Button
            size="lg"
            className="mt-4 h-auto min-h-11 w-full gap-2 whitespace-normal text-base"
            onClick={() => onAgain(file)}
          >
            <RotateCw className="h-4 w-4 shrink-0" aria-hidden />
            {t("lastPrint.again")}
          </Button>
        </>
      )}
      <TimelapseVideo key={print.timelapse} print={print} />
    </section>
  );
}
