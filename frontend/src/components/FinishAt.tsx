import { useEffect, useId, useState } from "react";
import type { LaterWarmth } from "@/lib/api";
import { finishAt, lastFinish } from "@/lib/finish";
import { useI18n } from "@/lib/i18n";

/** Whether to have the print over at a given time, rather than start it now. */
export function FinishAt({
  lasts,
  time,
  warmth,
  pauses,
  stirs,
  hindered,
  onChange,
}: {
  /** How long the print takes, in seconds. */
  lasts: number;
  /** When it is to be over, as "hh:mm"; null for it to start now. */
  time: string | null;
  /** What it waits for besides, null for nothing; undefined if not known. */
  warmth: LaterWarmth | null | undefined;
  /** It is to be paused to see that it holds. */
  pauses: boolean;
  /** The resin is stirred first, which *lasts* counts. */
  stirs: boolean;
  /** Something else keeps it from being set for later, and is said. */
  hindered: boolean;
  onChange: (time: string | null) => void;
}) {
  const { t, clock } = useI18n();
  const field = useId();
  const said = useId();
  // The day it would be over can change while this is on screen.
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(timer);
  }, []);
  const end = time === null ? null : finishAt(time, lasts, now);
  const starts = end !== null && Math.round(end / 1000) - lasts;
  return (
    <div className="grid gap-3">
      <label className="flex items-start gap-3">
        <input
          type="checkbox"
          checked={time !== null}
          onChange={(event) =>
            onChange(event.target.checked ? lastFinish() : null)
          }
          className="mt-0.5 h-5 w-5 shrink-0 accent-signal-ink ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
        />
        <span className="min-w-0 font-medium">{t("finish.choose")}</span>
      </label>
      {time !== null && (
        <div className="flex flex-wrap items-center gap-3 pl-8">
          <label htmlFor={field}>{t("finish.at")}</label>
          <input
            id={field}
            type="time"
            value={time}
            aria-describedby={said}
            onChange={(event) => onChange(event.target.value)}
            className="h-11 rounded-lg border border-input bg-background px-3 text-base ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
          />
        </div>
      )}
      {/* There before it has anything to say, so that it is read out. */}
      <div
        id={said}
        role="status"
        className="grid gap-1 pl-8 text-sm text-muted-foreground empty:absolute"
      >
        {time !== null && !hindered && (
          <>
            {pauses && (
              <p className="font-medium text-foreground">
                {t("finish.pauses")}
              </p>
            )}
            <p>
              {warmth === undefined
                ? t("finish.warmthUnknown")
                : starts === false
                  ? t("finish.noTime")
                  : [
                      t(stirs ? "waiting.stirsAt" : "finish.starts", {
                        time: clock(starts),
                      }),
                      warmth?.heats && t("finish.heats"),
                      warmth && t("finish.warms"),
                      t("finish.leave"),
                    ]
                      .filter(Boolean)
                      .join(" ")}
            </p>
          </>
        )}
      </div>
    </div>
  );
}
