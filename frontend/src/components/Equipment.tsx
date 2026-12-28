import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, Fan, Flame, Lightbulb, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  api,
  type EquipmentKind,
  type EquipmentNow,
  type EquipmentOne,
  type EquipmentToConfirm,
} from "@/lib/api";
import { useFocusWithin } from "@/hooks/use-focus-within";
import { ErrorLine, WhatToDo } from "@/components/WhatToDo";
import { saidByThePage } from "@/lib/errors";
import { problemText } from "@/lib/homeAssistant";
import { useI18n, type TextKey } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const KEY = ["equipment"];
const EVERY_MS = 10_000;
// Some plugs take a moment to say that they did what they were told.
const SOON_MS = 2_000;
const WAITED_FOR_MS = 20_000;

const ICONS = { heater: Flame, fan: Fan, light: Lightbulb };

const CONFIRM: Record<EquipmentToConfirm, TextKey> = {
  away: "equipment.confirm.away",
  printing: "equipment.confirm.printing",
  heating: "equipment.confirm.heating",
};

interface Asked {
  kind: EquipmentKind;
  on: boolean;
}

/** What went wrong with the last thing asked, and of which. */
interface Wrong {
  kind: EquipmentKind;
  text: ReactNode;
  /** What it was asked to be, where it may still come to be so. */
  on?: boolean;
}

/**
 * The heater, the fan and the light, on the dashboard: those that are set up.
 * What is shown is what Home Assistant says, not what was just asked for.
 * *folded*: in a line, which opens, while something else matters more.
 */
export function Equipment({ folded = false }: { folded?: boolean }) {
  const [open, setOpen] = useState(false);
  const panel = useId();
  const { t, lang, number, clock } = useI18n();
  const queryClient = useQueryClient();
  // Told to do something, and yet to say that it did.
  const [awaited, setAwaited] = useState<Asked | null>(null);
  const [sending, setSending] = useState<Asked | null>(null);
  const [toConfirm, setToConfirm] = useState<
    (Asked & { why: EquipmentToConfirm }) | null
  >(null);
  const [wrong, setWrong] = useState<Wrong | null>(null);
  // Known at once: two presses can come before the page is drawn again.
  const underWay = useRef(false);
  // The buttons of one whose state is not known go once it is, and with them
  // the one that had focus; and the other way round.
  const focus = useFocusWithin();
  const focused = useRef<EquipmentKind | null>(null);

  const { data } = useQuery({
    queryKey: KEY,
    queryFn: () => api.equipment(),
    refetchInterval: awaited ? SOON_MS : EVERY_MS,
  });

  const stateOf = (kind: EquipmentKind) =>
    data?.equipment.find((one) => one.id === kind)?.state;
  const obeyed =
    awaited !== null && stateOf(awaited.kind) === (awaited.on ? "on" : "off");
  useEffect(() => {
    if (!awaited) return;
    if (obeyed) {
      setAwaited(null);
      return;
    }
    const waited = setTimeout(() => {
      setAwaited(null);
      setWrong({
        kind: awaited.kind,
        text: t("equipment.notConfirmed"),
        on: awaited.on,
      });
    }, WAITED_FOR_MS);
    return () => clearTimeout(waited);
  }, [awaited, obeyed, t]);

  // Late, or asked again by Meepearl, but it did: nothing is wrong any more.
  const obeyedLate =
    wrong?.on !== undefined &&
    stateOf(wrong.kind) === (wrong.on ? "on" : "off");
  useEffect(() => {
    if (obeyedLate) setWrong(null);
  }, [obeyedLate]);

  useEffect(() => {
    if (!focus.lost()) return;
    focus.forget();
    document
      .querySelector<HTMLElement>(
        `[data-equipment="${focused.current}"] button`,
      )
      ?.focus();
    // `focus` is new at every drawing; what it notes is not.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data]);

  if (!data?.equipment.length) return null;

  const send = async (kind: EquipmentKind, on: boolean, confirmed: boolean) => {
    if (underWay.current) return;
    underWay.current = true;
    setSending({ kind, on });
    setAwaited(null);
    setWrong(null);
    try {
      const { confirm, problem, now } = await api.switchEquipment(
        kind,
        on,
        confirmed,
      );
      if (confirm) {
        setToConfirm({ kind, on, why: confirm });
        return;
      }
      if (now) {
        // One asked for before this would bring back what was.
        await queryClient.cancelQueries({ queryKey: KEY });
        queryClient.setQueryData<EquipmentNow>(KEY, now);
      }
      if (problem) {
        const unlimited = kind === "fan" && on && problem === "no_timer";
        setWrong({
          kind,
          text: `${t(unlimited ? "equipment.fan.unlimited" : "equipment.notDone")} ${t(problemText(problem))}`,
          // A fan that is on is what the reader is warned of.
          on: unlimited ? undefined : on,
        });
      } else setAwaited({ kind, on });
    } catch (failure) {
      if (!saidByThePage(failure)) {
        setWrong({ kind, text: <ErrorLine error={failure} />, on });
      }
    } finally {
      underWay.current = false;
      setSending(null);
    }
  };

  const goesOff = ({ id, state, until, off_at }: EquipmentOne) => {
    if (state !== "on" || id === "light") return null;
    if (until) return t(`equipment.until.${until}`);
    if (off_at) return t("equipment.offAt", { time: clock(off_at) });
    return t(id === "heater" ? "equipment.notLimited" : "equipment.untilAsked");
  };

  // What it is asked to do goes on being told of once it is opened.
  const shown = !folded || open;
  const inShort = [
    data.temperature &&
      `${number(data.temperature.degrees, 1)}\u00a0${data.temperature.unit}`,
    ...data.equipment.map(({ id, state }) =>
      t("equipment.one", {
        name: t(`equipment.${id}`),
        state: t(`equipment.state.${state ?? "unknown"}`),
      }),
    ),
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <section aria-label={t("equipment.title")} className="card p-4.5">
      {folded ? (
        <h2>
          <button
            type="button"
            aria-expanded={open}
            aria-controls={panel}
            onClick={() => setOpen(!open)}
            className="-m-2 flex w-[calc(100%+1rem)] items-center justify-between gap-3 rounded-lg p-2 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <span className="min-w-0">
              <span className="block text-base font-semibold">
                {t("equipment.title")}
              </span>
              <span className="block font-body text-sm font-normal leading-relaxed text-muted-foreground">
                {inShort}
              </span>
            </span>
            <ChevronDown
              className={cn("h-5 w-5 shrink-0", open && "rotate-180")}
              aria-hidden
            />
          </button>
        </h2>
      ) : (
        <h2 className="mb-2 text-base font-semibold">{t("equipment.title")}</h2>
      )}
      <div id={panel} hidden={!shown}>
        <ul className="signals divide-y" {...focus.area}>
          {data.equipment.map((one) => {
            const { id, state } = one;
            const Icon = ICONS[id];
            const name = t(`equipment.${id}`);
            const busy = sending?.kind === id || awaited?.kind === id;
            const warmth = id === "heater" ? data.temperature : null;
            const press = (on: boolean) => send(id, on, false);
            return (
              <li
                key={id}
                data-equipment={id}
                onFocus={() => {
                  focused.current = id;
                }}
                className="py-3 last:pb-0"
              >
                <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
                  <Icon
                    className="h-5 w-5 shrink-0 text-muted-foreground"
                    aria-hidden
                  />
                  <div className="min-w-0 flex-1 basis-[calc(6rem*var(--letters))]">
                    <p className="text-base font-medium">{name}</p>
                    <p
                      id={`equipment-${id}`}
                      className="text-sm leading-relaxed text-muted-foreground"
                    >
                      {[
                        t(`equipment.state.${state ?? "unknown"}`),
                        warmth &&
                          `${number(warmth.degrees, 1)}\u00a0${warmth.unit}`,
                        goesOff(one),
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </p>
                  </div>
                  {busy && (
                    <Loader2
                      className="h-4 w-4 animate-spin text-muted-foreground"
                      aria-hidden
                    />
                  )}
                  {state ? (
                    <button
                      type="button"
                      role="switch"
                      aria-checked={state === "on"}
                      aria-label={name}
                      aria-describedby={`equipment-${id}`}
                      aria-disabled={sending !== null}
                      onClick={() => press(state !== "on")}
                      className="-m-2 flex h-12 items-center rounded-full p-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    >
                      <span
                        className={cn(
                          "flex h-8 w-14 items-center rounded-full border-2 p-0.5 transition-colors",
                          state === "on"
                            ? "justify-end border-signal-ink bg-signal"
                            : "justify-start border-input bg-off",
                        )}
                      >
                        <span className="pearl h-6 w-6 rounded-full border border-transparent forced-colors:bg-[ButtonText]" />
                      </span>
                    </button>
                  ) : (
                    // Neither on nor off as far as is known: both can be asked.
                    <div className="flex gap-2">
                      {[true, false].map((on) => (
                        <Button
                          key={String(on)}
                          variant="secondary"
                          className="h-11"
                          aria-label={`${t(on ? "equipment.on" : "equipment.off")} (${name})`}
                          aria-disabled={sending !== null}
                          onClick={() => press(on)}
                        >
                          {t(on ? "equipment.on" : "equipment.off")}
                        </Button>
                      ))}
                    </div>
                  )}
                </div>
                <p
                  role="status"
                  className="text-sm leading-relaxed text-muted-foreground"
                >
                  {awaited?.kind === id && !obeyed && t("equipment.awaited")}
                </p>
                {wrong?.kind === id && (
                  <p
                    role="alert"
                    className="mt-1 text-base leading-relaxed text-danger"
                  >
                    {wrong.text}
                    {/* What Meepearl refused has its own way to the guide. */}
                    {typeof wrong.text === "string" && (
                      <>
                        {" "}
                        <WhatToDo at="home-assistant.help-switches" />
                      </>
                    )}
                  </p>
                )}
              </li>
            );
          })}
        </ul>
        {data.problem && !wrong && (
          <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
            {t(problemText(data.problem))}{" "}
            <WhatToDo at="home-assistant.help-switches" />
          </p>
        )}
      </div>

      <Dialog
        open={toConfirm !== null}
        onOpenChange={(open) => !open && setToConfirm(null)}
      >
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>
              {t(
                toConfirm?.kind === "heater"
                  ? "equipment.confirm.heaterOn"
                  : "equipment.confirm.fanOff",
              )}
            </DialogTitle>
            <DialogDescription>
              {toConfirm && t(CONFIRM[toConfirm.why])}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="gap-2 sm:gap-0">
            {/* First, and so the one a hasty Enter lands on. */}
            <Button
              type="button"
              variant="ghost"
              autoFocus
              onClick={() => setToConfirm(null)}
            >
              {t("equipment.confirm.leave")}
            </Button>
            <Button
              type="button"
              onClick={() => {
                if (toConfirm) send(toConfirm.kind, toConfirm.on, true);
                setToConfirm(null);
              }}
            >
              {t(toConfirm?.on ? "equipment.on" : "equipment.off")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
}
