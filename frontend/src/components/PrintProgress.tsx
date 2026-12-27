import { Progress } from "@/components/ui/progress";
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

export function PrintProgress({ job }: PrintProgressProps) {
  const { t, lang, duration, percent: asPercent, clock } = useI18n();
  // Within the bar's ends, whatever the printer says.
  const progress = Math.min(100, Math.max(0, job.progress));
  const percent = asPercent(progress, 1);
  // Some printers say that they print, and no more.
  const known = !job.progressUnknown;

  return (
    <div className="grid gap-4">
      {/* When it ends is what one comes to see; how far it is, where that is
          not known. The bar below says the second to a screen reader. */}
      {job.endsAt ? (
        <p>
          <span className="block text-base text-muted-foreground">
            {t("print.endsAt")}
          </span>{" "}
          <span className="block text-5xl font-bold sm:text-6xl">
            {clock(job.endsAt)}
          </span>
          {job.timeLeftSource && (
            <span className="mt-1 block text-sm text-muted-foreground">
              {t(
                job.timeLeftSource === "observed"
                  ? "print.endsAt.observed"
                  : "print.endsAt.file",
              )}
            </span>
          )}
        </p>
      ) : !known ? (
        <p className="text-base text-muted-foreground">
          {t("print.progress.unknown")}
        </p>
      ) : (
        <p className="text-5xl font-bold sm:text-6xl" aria-hidden>
          {percent}
        </p>
      )}

      {known && (
        <>
          <Progress
            value={progress}
            aria-label={t("print.progress")}
            aria-valuetext={percent}
            className="h-3 bg-muted"
          />

          <div className="flex flex-wrap justify-between gap-x-4 gap-y-1 text-base">
            {job.endsAt ? (
              <span className="font-semibold" aria-hidden>
                {percent}
              </span>
            ) : null}
            {job.currentLayer > 0 && (
              <span>
                {job.totalLayers > 0
                  ? t("print.layerOf", {
                      layer: formatCount(lang, job.currentLayer),
                      layers: formatCount(lang, job.totalLayers),
                    })
                  : t("print.layerAlone", {
                      layer: formatCount(lang, job.currentLayer),
                    })}
              </span>
            )}
          </div>

          {/* Neither time is measured: both come from the percentage. */}
          {job.elapsedTime + job.remainingTime > 0 && (
            <dl className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
              {(
                [
                  ["print.elapsed", job.elapsedTime],
                  ["print.remaining", job.remainingTime],
                ] as const
              ).map(([label, secs]) => (
                <div key={label} className="flex gap-1.5">
                  <dt className="text-muted-foreground">{t(label)}</dt>
                  <dd className="font-medium">{duration(secs)}</dd>
                </div>
              ))}
            </dl>
          )}
        </>
      )}

      <p>
        <span className="sr-only">{t("print.file")}</span>{" "}
        <span className="break-all font-mono text-sm text-muted-foreground">
          {job.fileName}
        </span>
      </p>
    </div>
  );
}
