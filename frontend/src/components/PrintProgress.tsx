import { useState } from "react";
import { ObjectReached } from "@/components/ObjectReached";
import { Progress } from "@/components/ui/progress";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { formatCount } from "@/lib/i18n/core";

export interface PrintJob {
  fileName: string;
  currentLayer: number;
  totalLayers: number;
  /** The printer does not say how far it is. */
  progressUnknown?: boolean;
  progress: number;
  elapsedTime: number;
  remainingTime: number;
  status: string;
  /** When the print is expected to end (seconds since the epoch), or
   * null while paused or not yet known. */
  endsAt?: number | null;
  /** Where the remaining time comes from, when it is known. */
  timeLeftSource?: "file" | "observed";
}

interface PrintProgressProps {
  job: PrintJob;
}

/** Its object, as far as it is printed; nothing where the file has none. */
function PrintFigure({ fileName, done }: { fileName: string; done: number }) {
  const [missing, setMissing] = useState(false);
  if (!fileName || missing) return null;
  return (
    <div className="mb-2 h-[min(22vh,12rem)] lg:h-[min(30vh,16rem)]">
      <ObjectReached
        url={api.filePreviewUrl(fileName, 0)}
        done={done}
        onMissing={() => setMissing(true)}
      />
    </div>
  );
}

export function PrintProgress({ job }: PrintProgressProps) {
  const { t, lang, duration, percent: asPercent, clock } = useI18n();
  // Within the bar's ends, whatever the printer says.
  const progress = Math.min(100, Math.max(0, job.progress));
  // Never 100 before it is over.
  const [, figure, sign] = /^(.*?)(\s*%)$/.exec(
    asPercent(Math.floor(progress), 0),
  ) ?? [null, String(Math.floor(progress)), ""];
  // Some printers say that they print, and no more.
  const known = !job.progressUnknown;

  return (
    <div className="grid justify-items-center gap-2 text-center">
      <PrintFigure
        key={job.fileName}
        fileName={job.fileName}
        done={
          job.totalLayers > 0
            ? job.currentLayer / job.totalLayers
            : progress / 100
        }
      />
      {/* The one large figure. The bar below says it to a screen reader. */}
      {known ? (
        <p className="figures text-[5rem] leading-none" aria-hidden>
          {figure}
          <small className="text-[0.42em]">{sign}</small>
        </p>
      ) : (
        <p className="text-lg text-muted-foreground">
          {t("print.progress.unknown")}
        </p>
      )}
      {known && (
        <Progress
          value={progress}
          aria-label={t("print.progress")}
          aria-valuetext={asPercent(progress, 1)}
          className="my-2 h-2.5 max-w-sm"
        />
      )}

      {job.endsAt ? (
        <div>
          <p className="text-balance text-lg font-medium">
            {job.remainingTime > 0
              ? t("print.left", {
                  duration: duration(job.remainingTime),
                  time: clock(job.endsAt),
                })
              : `${t("print.endsAt")} ${clock(job.endsAt)}`}
          </p>
          {job.timeLeftSource && (
            <p className="text-sm text-muted-foreground">
              {t(
                job.timeLeftSource === "observed"
                  ? "print.endsAt.observed"
                  : "print.endsAt.file",
              )}
            </p>
          )}
        </div>
      ) : null}

      <p className="[overflow-wrap:anywhere]">
        <span className="sr-only">{t("print.file")}</span>{" "}
        <span className="text-muted-foreground">{job.fileName}</span>
      </p>

      {known && (
        <div className="flex flex-wrap justify-center gap-x-6 gap-y-1 text-sm">
          {job.currentLayer > 0 && (
            <p>
              {job.totalLayers > 0
                ? t("print.layerOf", {
                    layer: formatCount(lang, job.currentLayer),
                    layers: formatCount(lang, job.totalLayers),
                  })
                : t("print.layerAlone", {
                    layer: formatCount(lang, job.currentLayer),
                  })}
            </p>
          )}
          {/* Neither time is measured: both come from the percentage. */}
          {job.elapsedTime + job.remainingTime > 0 && (
            <dl className="flex flex-wrap justify-center gap-x-6 gap-y-1">
              {(
                [
                  ["print.elapsed", job.elapsedTime],
                  // Said above where the end is.
                  ...(job.endsAt
                    ? []
                    : [["print.remaining", job.remainingTime] as const]),
                ] as const
              ).map(([label, secs]) => (
                <div key={label} className="flex gap-1.5">
                  <dt className="text-muted-foreground">{t(label)}</dt>
                  <dd className="font-medium">{duration(secs)}</dd>
                </div>
              ))}
            </dl>
          )}
        </div>
      )}
    </div>
  );
}
