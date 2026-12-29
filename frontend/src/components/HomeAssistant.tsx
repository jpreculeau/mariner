import { Fragment, useLayoutEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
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
  type HomeAssistantLink,
  type HomeAssistantTrial,
} from "@/lib/api";
import { useAccess } from "@/lib/access";
import { ErrorLine, WhatToDo } from "@/components/WhatToDo";
import { saidByThePage } from "@/lib/errors";
import { problemText } from "@/lib/homeAssistant";
import { formatMoment, useI18n, type TextKey } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const KEY = ["home-assistant"];

type Field =
  | "address"
  | "token"
  | "notify"
  | "sensor"
  | "script"
  | "heater"
  | "heater_timer"
  | "fan"
  | "fan_timer"
  | "light";
// The minutes the server takes, for how long the heater waits for a print
// and how long the fan goes on after the printer; and what it begins with.
const MINUTES = { least: 5, most: 240, wait: 60, fan: 30 };
// The same for the temperature a print waits for, in degrees Celsius, and for
// the minutes it is to last.
const WARMTH = {
  warm_from: { least: 10, most: 40, first: 22 },
  warm_to: { least: 15, most: 50, first: 35 },
  warm_minutes: { least: 1, most: 30, first: 5 },
};
type Warm = keyof typeof WARMTH;
const WARM: Warm[] = ["warm_from", "warm_to", "warm_minutes"];
const EMPTY: Record<Field, string> = {
  address: "",
  token: "",
  notify: "",
  sensor: "",
  script: "",
  heater: "",
  heater_timer: "",
  fan: "",
  fan_timer: "",
  light: "",
};

/** The number typed, or nothing where the server would not take it. */
function minutesOf(
  typed: string,
  { least, most }: { least: number; most: number } = MINUTES,
): number | undefined {
  const given = Number(typed);
  const taken = Number.isInteger(given) && given >= least && given <= most;
  return taken ? given : undefined;
}

/** Fields that go with what is kept, but for those being changed. */
function useFollowing<T extends Record<string, unknown>>(kept: T) {
  const [entered, setEntered] = useState(kept);
  const last = useRef(kept);
  // Before anything is painted: the fields are never seen without what is
  // kept.
  // `kept` is new at every drawing: what is in it is compared.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useLayoutEffect(() => {
    const before = last.current;
    last.current = kept;
    if (Object.keys(kept).some((name) => kept[name] !== before[name]))
      setEntered((now) => {
        const next = { ...now };
        for (const name of Object.keys(kept) as (keyof T)[])
          if (now[name] === before[name]) next[name] = kept[name];
        return next;
      });
  });
  return [entered, setEntered] as const;
}

/**
 * The link to Home Assistant: set up and tried in one go, or removed. From
 * the local network alone. The token goes one way: it is never shown again.
 */
export function HomeAssistant() {
  const { t, lang, number } = useI18n();
  const { fromInternet } = useAccess();
  const queryClient = useQueryClient();
  const { data, error, refetch } = useQuery({
    queryKey: KEY,
    queryFn: () => api.homeAssistant(),
    enabled: !fromInternet,
    staleTime: 0,
  });
  const [doing, setDoing] = useState<"nothing" | "saving" | "removing">(
    "nothing",
  );
  const [asksRemoval, setAsksRemoval] = useState(false);
  const underWay = useRef(false);
  const firstField = useRef<HTMLInputElement>(null);
  const removeButton = useRef<HTMLButtonElement>(null);
  // What came of the last thing asked; `said` has it announced anew.
  const [outcome, setOutcome] = useState<{
    text: TextKey | { failure: unknown };
    wrong: boolean;
    said: number;
  } | null>(null);
  const said = useRef(0);
  const [warmth, setWarmth] = useState<HomeAssistantTrial["temperature"]>(null);

  const { address, notify, sensor, script, heater, heater_timer } =
    data ?? EMPTY;
  const { fan, fan_timer, light } = data ?? EMPTY;
  const [typed, setTyped] = useFollowing<Record<Field, string>>({
    address,
    // Typed once: kept by Meepearl from then on, and never told again.
    token: "",
    notify,
    sensor,
    script,
    heater,
    heater_timer,
    fan,
    fan_timer,
    light,
  });
  const [ticked, setTicked] = useFollowing({
    onFile: data?.heat_on_file ?? false,
    follows: data?.light_follows ?? false,
    ofResin: data?.light_resin ?? false,
    waitsWarm: data?.wait_warm ?? false,
  });
  const { onFile, follows, ofResin, waitsWarm } = ticked;
  const [minutesTyped, setMinutesTyped] = useFollowing({
    wait: String(data?.heat_wait_minutes ?? MINUTES.wait),
    after: String(data?.fan_minutes ?? MINUTES.fan),
  });
  const { wait, after } = minutesTyped;
  const [warm, setWarm] = useFollowing<Record<Warm, string>>({
    warm_from: String(data?.warm_from ?? WARMTH.warm_from.first),
    warm_to: String(data?.warm_to ?? WARMTH.warm_to.first),
    warm_minutes: String(data?.warm_minutes ?? WARMTH.warm_minutes.first),
  });
  const measured = typed.sensor.trim() !== "";
  const heated = typed.heater.trim() !== "";
  const aired = typed.fan.trim() !== "";
  // A plug is switched, and has no colour.
  const coloured = typed.light.trim().startsWith("light.");
  const { data: resins } = useQuery({
    queryKey: ["resins"],
    queryFn: () => api.resins(),
    enabled: coloured && follows,
  });

  const tell = (text: TextKey | { failure: unknown }, wrong: boolean) =>
    setOutcome({ text, wrong, said: ++said.current });

  const carryOut = async (
    what: "saving" | "removing",
    act: () => Promise<void>,
  ) => {
    if (underWay.current) return;
    underWay.current = true;
    setDoing(what);
    setOutcome(null);
    setWarmth(null);
    try {
      await act();
    } catch (failure) {
      if (!saidByThePage(failure)) tell({ failure }, true);
    } finally {
      underWay.current = false;
      setDoing("nothing");
    }
  };

  const keep = async (changes: Parameters<typeof api.saveHomeAssistant>[0]) => {
    const kept = await api.saveHomeAssistant(changes);
    queryClient.setQueryData<HomeAssistantLink>(KEY, kept);
    // The fan may be another, or be followed no more.
    queryClient.invalidateQueries({ queryKey: ["upkeep"] });
    // A robot can be one of its scripts.
    queryClient.invalidateQueries({ queryKey: ["robots", "settings"] });
    // As it was kept, which can be the same as before.
    setTyped({
      address: kept.address,
      token: "",
      notify: kept.notify,
      sensor: kept.sensor,
      script: kept.script,
      heater: kept.heater,
      heater_timer: kept.heater_timer,
      fan: kept.fan,
      fan_timer: kept.fan_timer,
      light: kept.light,
    });
  };

  // What is asked to be kept, the token aside.
  const { token, ...names } = typed;
  const waits = measured && waitsWarm;
  const [from, to, minutes] = WARM.map((name) =>
    minutesOf(warm[name], WARMTH[name]),
  );
  const asked = {
    ...names,
    heat_on_file: heated && onFile,
    wait_warm: waits,
    ...(waits ? { warm_from: from, warm_to: to, warm_minutes: minutes } : {}),
    light_follows: coloured && follows,
    light_resin: coloured && follows && ofResin,
    ...(heated ? { heat_wait_minutes: minutesOf(wait) } : {}),
    ...(aired ? { fan_minutes: minutesOf(after) } : {}),
  };

  const save = (event: FormEvent) => {
    event.preventDefault();
    carryOut("saving", async () => {
      if (heated && !typed.heater_timer.trim()) {
        tell("homeAssistant.timerNeeded", true);
        return;
      }
      if (aired && !typed.fan_timer.trim()) {
        tell("homeAssistant.fanTimerNeeded", true);
        return;
      }
      if ((heated && !minutesOf(wait)) || (aired && !minutesOf(after))) {
        tell("homeAssistant.waitNotValid", true);
        return;
      }
      if (
        waits &&
        !(
          from &&
          to &&
          minutes &&
          from < to &&
          (!heated || minutes < Number(wait))
        )
      ) {
        tell("homeAssistant.warmNotValid", true);
        return;
      }
      await keep({
        enabled: true,
        // The messages are in the language this page is read in.
        language: lang,
        ...asked,
        ...(token.trim() ? { token } : {}),
      });
      const { problem, temperature } = await api.tryHomeAssistant();
      setWarmth(temperature);
      if (problem) tell(problemText(problem), true);
      else
        tell(
          typed.notify ? "homeAssistant.sent" : "homeAssistant.works",
          false,
        );
    });
  };

  const remove = () =>
    carryOut("removing", async () => {
      await keep({
        enabled: false,
        ...EMPTY,
        heat_on_file: false,
        wait_warm: false,
        light_follows: false,
        light_resin: false,
      });
      tell("homeAssistant.removed", false);
      // The button goes with the link it removed.
      firstField.current?.focus();
    });

  if (fromInternet) {
    return (
      <p className="text-base leading-relaxed">
        {t("homeAssistant.localOnly")}
      </p>
    );
  }
  if (!data) {
    if (!error || saidByThePage(error)) return null;
    return (
      <div className="grid justify-items-start gap-3">
        <p role="alert" className="text-base text-danger">
          <ErrorLine error={error} />
        </p>
        <Button variant="secondary" onClick={() => refetch()}>
          {t("files.error.retry")}
        </Button>
      </div>
    );
  }

  const { last } = data;
  const changed =
    token.trim() !== "" ||
    (Object.keys(asked) as (keyof typeof asked)[]).some((name) => {
      const value = asked[name];
      return (typeof value === "string" ? value.trim() : value) !== data[name];
    });
  // In sight for as long as it has something to say.
  const inSight = changed || doing !== "nothing" || outcome !== null;
  // What comes back takes the place of what is there.
  const busy = doing !== "nothing";
  const drawn = (field: Field) => (
    <div key={field} className="grid gap-1.5">
      <label
        htmlFor={`home-assistant-${field}`}
        className="text-sm font-medium"
      >
        {t(`homeAssistant.${field}`)}
      </label>
      <input
        ref={field === "address" ? firstField : undefined}
        id={`home-assistant-${field}`}
        type={field === "token" ? "password" : "text"}
        // Not a password of this page's: a browser is not to fill one in.
        autoComplete={field === "token" ? "new-password" : "off"}
        autoCapitalize="none"
        spellCheck={false}
        value={typed[field]}
        readOnly={busy}
        aria-describedby={`home-assistant-${field}-hint`}
        onChange={(event) => {
          const { value } = event.target;
          setTyped((before) => ({ ...before, [field]: value }));
        }}
        className="flex h-11 w-full rounded-lg border border-input bg-background px-4 py-1 text-base scroll-mb-64 ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      />
      <p
        id={`home-assistant-${field}-hint`}
        className="text-sm leading-relaxed text-muted-foreground"
      >
        {t(
          field === "token" && data.token_set
            ? "homeAssistant.token.kept"
            : `homeAssistant.${field}.hint`,
        )}
      </p>
    </div>
  );
  // Set up here, one of the printer's own stays to be seen and removed.
  const equipment = (kind: "heater" | "fan" | "light") =>
    data.built_in.includes(kind) && !data[kind] ? (
      <p className="text-base leading-relaxed">
        {t(`homeAssistant.builtIn.${kind}`)}
      </p>
    ) : (
      drawn(kind)
    );
  const tick = (
    label: TextKey,
    checked: boolean,
    change: (checked: boolean) => void,
  ) => (
    <label className="flex min-h-11 items-center gap-3 text-base leading-relaxed">
      <input
        type="checkbox"
        checked={checked}
        aria-disabled={busy}
        onChange={(event) => !busy && change(event.target.checked)}
        className="h-5 w-5 shrink-0 scroll-mb-64 accent-signal-ink ring-offset-card focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 aria-disabled:opacity-50"
      />
      {t(label)}
    </label>
  );
  const minutesField = (
    id: string,
    label: TextKey,
    value: string,
    change: (value: string) => void,
    { least, most }: { least: number; most: number } = MINUTES,
  ) => (
    <div className="grid gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {t(label)}
      </label>
      <input
        id={id}
        type="number"
        inputMode="numeric"
        min={least}
        max={most}
        value={value}
        readOnly={busy}
        onChange={(event) => change(event.target.value)}
        className="flex h-11 w-28 rounded-lg border border-input bg-background px-4 py-1 text-base scroll-mb-64 ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      />
    </div>
  );
  const part = (title: TextKey) => (
    <h3 className="border-t pt-4 text-base font-semibold">{t(title)}</h3>
  );

  return (
    <form
      noValidate
      onSubmit={save}
      onChange={({ target }) => {
        // "Saved" is not said of what is typed next.
        setOutcome((was) => (was?.wrong ? was : null));
        // The row that comes to the bottom of the screen is not to cover it.
        if (!inSight)
          requestAnimationFrame(() =>
            (target as unknown as Element).scrollIntoView({ block: "nearest" }),
          );
      }}
      className="grid gap-4"
    >
      <p className="text-base leading-relaxed text-muted-foreground">
        {t("homeAssistant.intro")}
      </p>
      {!data.prints_followed && (
        <p className="text-base leading-relaxed">
          {t("homeAssistant.notFollowed")}
        </p>
      )}
      {part("homeAssistant.part.connection")}
      {drawn("address")}
      {drawn("token")}
      {part("homeAssistant.part.messages")}
      {drawn("notify")}
      {drawn("script")}
      {part("homeAssistant.part.temperature")}
      {drawn("sensor")}
      {measured && (
        <>
          {tick("homeAssistant.waitWarm", waitsWarm, (on) =>
            setTicked((now) => ({ ...now, waitsWarm: on })),
          )}
          {waitsWarm && (
            <div className="flex flex-wrap gap-4">
              {WARM.map((name) => (
                <Fragment key={name}>
                  {minutesField(
                    `home-assistant-${name}`,
                    `homeAssistant.${name}`,
                    warm[name],
                    (value) =>
                      setWarm((before) => ({ ...before, [name]: value })),
                    WARMTH[name],
                  )}
                </Fragment>
              ))}
            </div>
          )}
        </>
      )}
      {part("equipment.heater")}
      {equipment("heater")}
      {heated && drawn("heater_timer")}
      {heated && (
        <>
          <p className="text-base leading-relaxed">
            {t("homeAssistant.heating")}
          </p>
          {tick("homeAssistant.onFile", onFile, (on) =>
            setTicked((now) => ({ ...now, onFile: on })),
          )}
          {minutesField(
            "home-assistant-wait",
            "homeAssistant.wait",
            wait,
            (value) => setMinutesTyped((now) => ({ ...now, wait: value })),
          )}
        </>
      )}
      {part("equipment.fan")}
      {equipment("fan")}
      {aired && (
        <>
          {drawn("fan_timer")}
          <p className="text-base leading-relaxed">
            {t("homeAssistant.airing")}
          </p>
          {minutesField(
            "home-assistant-after",
            "homeAssistant.after",
            after,
            (value) => setMinutesTyped((now) => ({ ...now, after: value })),
          )}
        </>
      )}
      {part("equipment.light")}
      {equipment("light")}
      {coloured &&
        tick("homeAssistant.follows", follows, (on) =>
          setTicked((now) => ({ ...now, follows: on })),
        )}
      {coloured &&
        follows &&
        ((data?.light_resin ?? false) || !!resins?.resins.length) &&
        tick("homeAssistant.ofResin", ofResin, (on) =>
          setTicked((now) => ({ ...now, ofResin: on })),
        )}
      <div
        className={cn(
          "grid gap-3",
          // Above the menu, which is at the bottom on a phone.
          inSight &&
            "sticky bottom-[calc(5.5rem+env(safe-area-inset-bottom))] z-10 -mx-4.5 border-y bg-card px-4.5 py-3 lg:bottom-0 [@media(max-height:24rem)]:static",
        )}
      >
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <Button
            type="submit"
            className="gap-2"
            aria-disabled={doing !== "nothing"}
          >
            {doing === "saving" && (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
            )}
            {t("homeAssistant.save")}
          </Button>
          <p aria-live="polite" className="text-base font-medium">
            {changed && t("homeAssistant.unsaved")}
          </p>
        </div>
        {outcome && (
          <p
            key={outcome.said}
            role={outcome.wrong ? "alert" : "status"}
            className={`text-base leading-relaxed ${outcome.wrong ? "text-danger" : ""}`}
          >
            {typeof outcome.text === "string" ? (
              <>
                {t(outcome.text)}
                {outcome.wrong && (
                  <>
                    {" "}
                    <WhatToDo at="home-assistant.help-home-assistant-link" />
                  </>
                )}
              </>
            ) : (
              <ErrorLine error={outcome.text.failure} />
            )}
            {warmth &&
              ` ${t("homeAssistant.warmth", {
                degrees: `${number(warmth.degrees, 1)}\u00a0${warmth.unit}`,
              })}`}
          </p>
        )}
      </div>
      {data.enabled && last && !outcome && (
        <p className="text-sm leading-relaxed text-muted-foreground">
          {t(
            last.problem ? "homeAssistant.last.failed" : "homeAssistant.last",
            {
              date: formatMoment(lang, last.at),
            },
          )}{" "}
          {last.problem && (
            <>
              {t(problemText(last.problem))}{" "}
              <WhatToDo at="home-assistant.help-home-assistant-link" />
            </>
          )}
        </p>
      )}
      {(data.enabled || data.token_set) && (
        <div>
          <Button
            ref={removeButton}
            type="button"
            variant="danger"
            aria-disabled={doing !== "nothing"}
            onClick={() => {
              if (!underWay.current) setAsksRemoval(true);
            }}
          >
            {t("homeAssistant.remove")}
          </Button>
        </div>
      )}
      <Dialog open={asksRemoval} onOpenChange={setAsksRemoval}>
        <DialogContent
          className="sm:max-w-md"
          onCloseAutoFocus={(event) => {
            // The button that opened it may have gone with the link.
            event.preventDefault();
            (removeButton.current ?? firstField.current)?.focus();
          }}
        >
          <DialogHeader>
            <DialogTitle>{t("homeAssistant.remove.title")}</DialogTitle>
            <DialogDescription className="text-base leading-relaxed">
              {t("homeAssistant.remove.text")}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              type="button"
              variant="secondary"
              autoFocus
              onClick={() => setAsksRemoval(false)}
            >
              {t("common.cancel")}
            </Button>
            <Button
              type="button"
              variant="destructive"
              onClick={() => {
                setAsksRemoval(false);
                remove();
              }}
            >
              {t("homeAssistant.remove")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </form>
  );
}
