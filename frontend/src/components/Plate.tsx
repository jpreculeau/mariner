import { useEffect, useId, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { HelpCircle, Info, MoveVertical, TriangleAlert } from "lucide-react";
import { ErrorLine } from "@/components/WhatToDo";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { toast } from "@/components/ui/sonner";
import { focusContent, useFocusWithin } from "@/hooks/use-focus-within";
import { PLATE } from "@/hooks/use-plate";
import { api, type PlateLook, type PlateWork } from "@/lib/api";
import { errorText, saidByThePage } from "@/lib/errors";
import { helpForError } from "@/lib/help";
import { useI18n } from "@/lib/i18n";
import {
  hideWarning,
  isHeatWanted,
  isWarningHidden,
  keepHeat,
  keepMinutes,
  lastMinutes,
  MINUTES,
} from "@/lib/plate";
import { FIELD } from "@/lib/printerModels";

const BOX =
  "mt-0.5 h-5 w-5 shrink-0 accent-signal-ink ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2";

/** How near the film it goes unless the configuration says otherwise, and
 * from where on it goes no nearer than where it vibrates. */
const NEAREST_MM = 0.5;
const LOW_MM = 3;

/** Asked before the plate moves: for how long, and what cannot be seen. */
export function PlateDialog({
  what,
  canHeat,
  stirsDownTo,
  onClose,
}: {
  what: PlateWork;
  canHeat: boolean;
  /** How near the film it goes, in millimetres, where the server says so. */
  stirsDownTo?: number;
  onClose: () => void;
}) {
  const { t } = useI18n();
  const queryClient = useQueryClient();
  const field = useId();
  const question = useId();
  const [minutes, setMinutes] = useState(() => lastMinutes(what));
  const [heat, setHeat] = useState(isHeatWanted);
  // Kept higher up by the configuration, it is not to go to the film either.
  const canTouch = stirsDownTo !== undefined && stirsDownTo <= NEAREST_MM;
  const heats = what === "drip" && canHeat;
  // Hidden from the next time on: it does not go from under who reads it.
  const [warned] = useState(() => !isWarningHidden(what));
  const [hides, setHides] = useState(false);
  // Never kept: it is chosen each time, and what goes with it is looked at.
  const [touch, setTouch] = useState(false);
  const [checked, setChecked] = useState(false);
  const isMissing = touch && !checked;
  const [failure, setFailure] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const begin = async () => {
    if (busy || isMissing) return;
    setBusy(true);
    setFailure(null);
    try {
      // The question above was answered by the press.
      const look = await api.movePlate(
        what,
        minutes,
        what === "stir",
        heats && heat,
        touch,
      );
      keepMinutes(what, minutes);
      if (heats) keepHeat(heat);
      if (hides) hideWarning(what);
      // One asked for before this would bring back what was.
      await queryClient.cancelQueries({ queryKey: PLATE });
      queryClient.setQueryData<PlateLook>(PLATE, look);
      onClose();
    } catch (wrong) {
      if (!saidByThePage(wrong)) setFailure(wrong);
      setBusy(false);
    }
  };

  // Not while it is asked: closed then, it would look called off.
  const close = () => {
    if (!busy) onClose();
  };

  return (
    <Dialog open onOpenChange={close}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t(`plate.${what}`)}</DialogTitle>
          <DialogDescription className="pt-2 text-left text-base leading-relaxed text-foreground">
            {t(
              // An older server says nothing of it, and goes no lower.
              what === "stir" && (stirsDownTo ?? LOW_MM) >= LOW_MM
                ? "plate.stir.text.high"
                : `plate.${what}.text`,
            )}
          </DialogDescription>
        </DialogHeader>
        <div className="flex flex-wrap items-center gap-3">
          <label htmlFor={field}>{t("plate.minutes")}</label>
          <select
            id={field}
            value={minutes}
            onChange={(event) => setMinutes(Number(event.target.value))}
            className={`${FIELD} w-auto`}
          >
            {MINUTES.map((count) => (
              <option key={count} value={count}>
                {t(count === 1 ? "plate.minute" : "plate.count", { count })}
              </option>
            ))}
          </select>
        </div>
        {heats && (
          <label className="flex items-start gap-3">
            <input
              type="checkbox"
              checked={heat}
              onChange={(event) => setHeat(event.target.checked)}
              className={BOX}
            />
            <span className="min-w-0">{t("plate.heat")}</span>
          </label>
        )}
        {what === "stir" && canTouch && (
          <fieldset className="grid gap-3">
            <legend className="mb-2 font-medium">{t("plate.depth")}</legend>
            {([false, true] as const).map((down) => (
              <label key={String(down)} className="flex items-start gap-3">
                <input
                  type="radio"
                  name={`${field}-depth`}
                  checked={touch === down}
                  onChange={() => {
                    setTouch(down);
                    setChecked(false);
                  }}
                  className={BOX}
                />
                <span className="min-w-0">
                  {t(down ? "plate.depth.film" : "plate.depth.near")}
                </span>
              </label>
            ))}
          </fieldset>
        )}
        {/* There before it has anything to say, so that it is read out. */}
        <div role="status" className="empty:absolute">
          {touch && (
            <p className="flex gap-3 rounded-lg border border-danger p-4 leading-relaxed">
              <TriangleAlert
                className="mt-1 h-4 w-4 shrink-0 text-danger"
                aria-hidden
              />
              <span className="min-w-0">{t("plate.film.warning")}</span>
            </p>
          )}
        </div>
        {touch && (
          <label className="flex items-start gap-3 font-medium">
            <input
              type="checkbox"
              checked={checked}
              onChange={(event) => setChecked(event.target.checked)}
              className={BOX}
            />
            <span className="min-w-0">{t("plate.film.checked")}</span>
          </label>
        )}
        {warned && (
          <div className="grid gap-3 rounded-lg border p-4">
            <p className="flex gap-3 leading-relaxed">
              <Info
                className="mt-1 h-4 w-4 shrink-0 text-signal-ink"
                aria-hidden
              />
              <span className="min-w-0">{t(`plate.${what}.warning`)}</span>
            </p>
            <label className="flex items-start gap-3">
              <input
                type="checkbox"
                checked={hides}
                onChange={(event) => setHides(event.target.checked)}
                className={BOX}
              />
              <span className="min-w-0">{t("plate.hide")}</span>
            </label>
          </div>
        )}
        <p className="flex gap-3 font-medium">
          <HelpCircle className="mt-1 h-4 w-4 shrink-0" aria-hidden />
          <span id={question} className="min-w-0">
            {t(`plate.${what}.question`)}
          </span>
        </p>
        <div role="alert" className="text-danger empty:absolute">
          {failure !== null && <ErrorLine error={failure} />}
        </div>
        <DialogFooter>
          {/* First, for a hasty Enter to move nothing. */}
          <Button
            type="button"
            variant="secondary"
            size="lg"
            autoFocus
            aria-describedby={question}
            aria-disabled={busy}
            onClick={close}
          >
            {t("start.notYet")}
          </Button>
          <Button
            type="button"
            size="lg"
            aria-disabled={busy || isMissing}
            onClick={begin}
          >
            {t(`plate.${what}.yes`)}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/** On the dashboard: the plate that moves, or why it stopped before time. */
export function PlateMoves({ look }: { look: PlateLook }) {
  const { t, lang, clock } = useI18n();
  const queryClient = useQueryClient();
  const underWay = useRef(false);
  const { moving, ended } = look;
  const rate = Math.round(moving?.per_second ?? 0);

  // The buttons go with what they are about, and with them what has focus.
  const focus = useFocusWithin();
  useEffect(() => {
    if (!focus.lost()) return;
    focusContent();
    focus.forget();
    // `focus` is new at every drawing; what it notes is not.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [moving?.id, moving?.stops, ended?.id]);

  const stop = async (id: string) => {
    if (underWay.current) return;
    underWay.current = true;
    try {
      const look = await api.stopPlate(id);
      await queryClient.cancelQueries({ queryKey: PLATE });
      queryClient.setQueryData<PlateLook>(PLATE, look);
    } catch (failure) {
      if (!saidByThePage(failure))
        toast.error(errorText(failure, t, lang), helpForError(failure));
      await queryClient.invalidateQueries({ queryKey: PLATE });
    } finally {
      underWay.current = false;
    }
  };

  return (
    <div className={moving || ended ? "mb-5" : undefined} {...focus.area}>
      {moving && (
        <section aria-labelledby="plate-moves" className="card p-4.5">
          <h2
            id="plate-moves"
            className="flex items-center gap-2 text-lg font-semibold"
          >
            <MoveVertical
              className="h-5 w-5 shrink-0 text-signal-ink"
              aria-hidden
            />
            {t(`plate.${moving.what}.now`)}
          </h2>
          <p role="status" className="mt-2 text-base leading-relaxed">
            {moving.stops
              ? t("plate.stops")
              : moving.ends_at === null
                ? t("plate.first")
                : t("plate.until", { time: clock(moving.ends_at) })}
          </p>
          {moving.then && !moving.stops && (
            <p className="mt-2 text-base leading-relaxed [overflow-wrap:anywhere]">
              {t("plate.then", { file: moving.then })}
            </p>
          )}
          {!moving.stops && (
            <Button
              size="lg"
              className="mt-4 w-full"
              onClick={() => stop(moving.id)}
            >
              {t("plate.stop")}
            </Button>
          )}
          {/* Below the button, which is not to move from under a finger. */}
          <div role="status">
            {!moving.stops && typeof moving.heated === "boolean" && (
              <p className="mt-3 text-base leading-relaxed">
                {t(moving.heated ? "plate.heated" : "plate.cold")}
              </p>
            )}
          </div>
          {/* Not in what is read out: it comes and goes. Its line stays, or
              the switches below would move from under a finger. */}
          <p
            data-testid="plate-rate"
            className="mt-3 min-h-6 text-base text-muted-foreground"
          >
            {!moving.stops &&
              rate > 0 &&
              t(rate === 1 ? "plate.onePerSecond" : "plate.perSecond", {
                count: rate,
              })}
          </p>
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
            <div className="min-w-0">
              <p className="font-semibold">{t(`plate.${ended.what}.ended`)}</p>
              <p className="mt-1 text-base leading-relaxed text-muted-foreground">
                {t(`plate.why.${ended.why}`)}
              </p>
              <Button
                variant="secondary"
                className="mt-3"
                onClick={() => stop(ended.id)}
              >
                {t("waiting.read")}
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
