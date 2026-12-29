import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import {
  AlarmClock,
  Loader2,
  MoveVertical,
  Send,
  Thermometer,
  TriangleAlert,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { toast } from "@/components/ui/sonner";
import { focusContent, useFocusWithin } from "@/hooks/use-focus-within";
import { PLATE } from "@/hooks/use-plate";
import { api, type Started } from "@/lib/api";
import { useFromInternet } from "@/lib/access";
import { helpForError } from "@/lib/help";
import { errorText, saidByThePage } from "@/lib/errors";
import { useI18n } from "@/lib/i18n";
import { useWaiting } from "@/hooks/use-waiting";
import { WAITING } from "@/lib/prints";

/**
 * On the dashboard: the print that waits until it is warm enough, or why the
 * last one that did was not started.
 */
export function PrintWaiting() {
  const { t, lang, number, clock, duration } = useI18n();
  const queryClient = useQueryClient();
  const { data } = useWaiting();
  const fromInternet = useFromInternet();
  const [doing, setDoing] = useState<"now" | "cancel" | null>(null);
  // Known at once: two presses can come before the page is drawn again.
  const underWay = useRef(false);
  const words = useRef({ t, lang });
  words.current = { t, lang };

  // While the resin is stirred for it, that is what is shown: by the plate
  // itself, but from the Internet, where nothing is said of it.
  const stirring = data?.waiting?.stirring ?? false;
  const waiting = stirring && !fromInternet ? null : (data?.waiting ?? null);
  const sending = data?.sending ?? null;
  const ended = data?.ended ?? null;
  const startsAt = waiting?.starts_at ?? null;
  const Sign = stirring
    ? MoveVertical
    : startsAt === null
      ? Thermometer
      : AlarmClock;

  // The buttons go with the wait, and with them what has focus.
  const focus = useFocusWithin();
  useEffect(() => {
    if (!focus.lost()) return;
    focusContent();
    focus.forget();
    // `focus` is new at every drawing; what it notes is not.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [waiting?.id, sending?.id, ended?.id]);

  const carryOut = async (
    what: "now" | "cancel",
    act: () => Promise<Started | void>,
  ) => {
    if (underWay.current) return;
    underWay.current = true;
    setDoing(what);
    try {
      const said = await act();
      if (what === "now") {
        toast.success(
          words.current.t(
            said?.sending
              ? "sending.title"
              : said?.stirring
                ? "stir.first.now"
                : "print.started",
          ),
        );
      }
    } catch (failure) {
      if (!saidByThePage(failure)) {
        toast.error(
          errorText(failure, words.current.t, words.current.lang),
          helpForError(failure),
        );
      }
    } finally {
      // Whatever came of it, what is shown may no longer be so.
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: WAITING }),
        queryClient.invalidateQueries({ queryKey: ["printStatus"] }),
        queryClient.invalidateQueries({ queryKey: ["equipment"] }),
        queryClient.invalidateQueries({ queryKey: PLATE }),
      ]);
      underWay.current = false;
      setDoing(null);
    }
  };

  const button = (
    what: "now" | "cancel",
    label: string,
    act: () => Promise<Started | void>,
  ) => (
    <Button
      variant="secondary"
      className="gap-2"
      aria-disabled={doing !== null}
      onClick={() => carryOut(what, act)}
    >
      {doing === what && (
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
      )}
      {label}
    </Button>
  );

  return (
    // Takes no room where it says nothing.
    <div
      className={waiting || sending || ended ? undefined : "-mb-5"}
      {...focus.area}
    >
      {waiting && (
        <section aria-labelledby="print-waiting" className="card p-4.5">
          <h2
            id="print-waiting"
            className="flex items-center gap-2 text-lg font-semibold"
          >
            <Sign className="h-5 w-5 shrink-0 text-signal-ink" aria-hidden />
            {t(
              stirring
                ? "plate.stir.now"
                : startsAt === null
                  ? "waiting.title"
                  : "waiting.planned",
            )}
          </h2>
          <p className="mt-2 text-muted-foreground [overflow-wrap:anywhere]">
            {waiting.file}
          </p>
          {startsAt !== null && !stirring && (
            <p className="mt-2 text-base leading-relaxed">
              {t(waiting.stir ? "waiting.stirsAt" : "waiting.startsAt", {
                time: clock(startsAt),
              })}{" "}
              {waiting.will_heat
                ? t("waiting.startsAt.heat")
                : waiting.warms && t("waiting.startsAt.warm")}
            </p>
          )}
          {!!waiting.stir && (
            <p className="mt-2 text-base leading-relaxed">
              {t("waiting.stir")}
            </p>
          )}
          {!stirring && (
            <p className="mt-2 text-base leading-relaxed">
              {waiting.temperature &&
                t("waiting.temperature", {
                  degrees: `${number(waiting.temperature.degrees, 1)}\u00a0${waiting.temperature.unit}`,
                  from: number(waiting.from, 0),
                  to: number(waiting.to, 0),
                })}{" "}
              {waiting.steady_in === null
                ? t(waiting.stir ? "waiting.until.stir" : "waiting.until", {
                    time: clock(waiting.ends_at),
                  })
                : t(waiting.stir ? "waiting.steady.stir" : "waiting.steady", {
                    duration: duration(Math.max(60, waiting.steady_in)),
                  })}
            </p>
          )}
          <div className="buttons mt-4 gap-3">
            {/* The plate moves for nobody who is not beside it. */}
            {!(fromInternet && waiting.stir) &&
              button("now", t("warmth.now"), () =>
                api.startWaiting(waiting.id, waiting.file),
              )}
            {button("cancel", t("waiting.cancel"), () =>
              api.cancelWaiting(waiting.id),
            )}
          </div>
        </section>
      )}
      {sending && (
        <section aria-labelledby="print-sending" className="card p-4.5">
          <h2
            id="print-sending"
            className="flex items-center gap-2 text-lg font-semibold"
          >
            <Send className="h-5 w-5 shrink-0 text-signal-ink" aria-hidden />
            {t("sending.title")}
          </h2>
          <p className="mt-2 text-muted-foreground [overflow-wrap:anywhere]">
            {sending.file}
          </p>
          <progress
            className="mt-3 h-2 w-full accent-signal-ink"
            aria-label={t("sending.title")}
            value={sending.sent}
            max={sending.size}
          />
          <p className="mt-2 text-base leading-relaxed">
            {t("sending.then", {
              percent: number(
                Math.floor((100 * sending.sent) / Math.max(1, sending.size)),
                0,
              ),
            })}
          </p>
          <div className="mt-4">
            {button("cancel", t("waiting.cancel"), () =>
              api.cancelWaiting(sending.id),
            )}
          </div>
        </section>
      )}
      {/* There before it has anything to say, so that it is read out. */}
      <div role="status">
        {ended && (
          <div className="flex gap-3 rounded-lg border border-danger p-4">
            <TriangleAlert
              className="h-6 w-6 shrink-0 text-danger"
              aria-hidden
            />
            <div className="min-w-0 [overflow-wrap:anywhere]">
              <p className="font-semibold">
                {t(
                  ended.why === "unsure"
                    ? "waiting.unsure"
                    : "waiting.notStarted",
                  { file: ended.file },
                )}
              </p>
              <p className="mt-1 text-base leading-relaxed text-muted-foreground">
                {t(`waiting.why.${ended.why}`)}{" "}
                {ended.heater_left_on && t("waiting.heaterLeft")}
              </p>
              <div className="mt-3">
                {button("cancel", t("waiting.read"), () =>
                  api.cancelWaiting(ended.id),
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
