import { useState } from "react";
import { ChevronDown } from "lucide-react";
import { Figurine } from "@/components/Figurine";
import { ObjectReached } from "@/components/ObjectReached";
import { Progress } from "@/components/ui/progress";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { formatCount } from "@/lib/i18n/core";
import { cn } from "@/lib/utils";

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
  const [missing, setMissing] = useState<string | null>(null);
  // Within the bar's ends, whatever the printer says.
  const progress = Math.min(100, Math.max(0, job.progress));
  // Never 100 before it is over.
  const [, figure, sign] = /^(.*?)(\s*%)$/.exec(
    asPercent(Math.floor(progress), 0),
  ) ?? [null, String(Math.floor(progress)), ""];
  // Some printers say that they print, and no more.
  const known = !job.progressUnknown;
  const pictured = job.fileName !== "" && missing !== job.fileName;
  // Without a picture of the object, the figurine goes up in its place.
  const stands = !pictured && known;
  const left = known && job.remainingTime > 0 ? job.remainingTime : 0;

  // Read by who wants to know more: none of it changes what is to be done.
  const details = [
    known &&
      job.currentLayer > 0 &&
      (job.totalLayers > 0
        ? t("print.layerOf", {
            layer: formatCount(lang, job.currentLayer),
            layers: formatCount(lang, job.totalLayers),
          })
        : t("print.layerAlone", {
            layer: formatCount(lang, job.currentLayer),
          })),
    // Neither time is measured: both come from the percentage.
    known &&
      job.elapsedTime > 0 &&
      t("print.elapsed", { duration: duration(job.elapsedTime) }),
    left > 0 &&
      job.timeLeftSource &&
      t(
        job.timeLeftSource === "observed"
          ? "print.endsAt.observed"
          : "print.endsAt.file",
      ),
    pictured && t("print.object"),
  ].filter(Boolean);

  return (
    // The object beside the figures on a phone, above them where there is room.
    <div
      className={cn(
        "grid items-center gap-x-4 lg:justify-items-center lg:text-center",
        (pictured || stands) &&
          "grid-cols-[minmax(4rem,2fr)_minmax(9rem,5fr)] lg:grid-cols-1",
      )}
    >
      {pictured && (
        <div
          key={job.fileName}
          className="flex h-32 justify-center lg:mb-2 lg:h-[min(30vh,16rem)]"
        >
          <ObjectReached
            url={api.filePreviewUrl(job.fileName, 0)}
            done={
              job.totalLayers > 0
                ? job.currentLayer / job.totalLayers
                : progress / 100
            }
            onMissing={() => setMissing(job.fileName)}
          />
        </div>
      )}
      {stands && (
        <div className="flex h-32 w-full items-center justify-center lg:mb-2 lg:h-[min(30vh,16rem)]">
          <Figurine
            reached={progress / 100}
            className="w-full max-w-32 lg:max-w-[min(30vh,16rem)]"
          />
        </div>
      )}
      <div className="grid w-full min-w-0 max-w-sm gap-1.5">
        {/* The one large figure. The bar says it to a screen reader. */}
        {known ? (
          <p
            className="figures text-[length:calc(4rem/var(--letters))] leading-none lg:text-[5rem]"
            aria-hidden
          >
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
            className="my-1 h-2.5"
          />
        )}
        {job.endsAt ? (
          <p className="text-lg font-semibold leading-snug">
            {t("print.endsAt", { time: clock(job.endsAt) })}
          </p>
        ) : null}
        {left > 0 && <p>{t("print.left", { duration: duration(left) })}</p>}
        <p className="text-muted-foreground [overflow-wrap:anywhere]">
          <span className="sr-only">{t("print.file")}</span> {job.fileName}
        </p>
      </div>
      {details.length > 0 && (
        <details className="group col-span-full w-full text-left">
          <summary className="flex min-h-11 cursor-pointer list-none items-center justify-center gap-1 rounded-lg text-sm text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
            {t("print.details")}
            <ChevronDown
              className="h-4 w-4 group-open:rotate-180"
              aria-hidden
            />
          </summary>
          <ul className="grid gap-1 pt-1 text-sm leading-relaxed">
            {details.map((said) => (
              <li key={said as string}>{said}</li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}
