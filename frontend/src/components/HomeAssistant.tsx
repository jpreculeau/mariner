import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  api,
  type HomeAssistantLink,
  type HomeAssistantProblem,
  type HomeAssistantTrial,
} from "@/lib/api";
import { useAccess } from "@/lib/access";
import { errorText, saidByThePage } from "@/lib/errors";
import { formatMoment, useI18n, type TextKey } from "@/lib/i18n";

const KEY = ["home-assistant"];

const PROBLEMS: Record<HomeAssistantProblem, TextKey> = {
  unreachable: "homeAssistant.problem.unreachable",
  no_answer: "homeAssistant.problem.no_answer",
  certificate: "homeAssistant.problem.certificate",
  not_secured: "homeAssistant.problem.not_secured",
  token_refused: "homeAssistant.problem.token_refused",
  unknown_target: "homeAssistant.problem.unknown_target",
  no_temperature: "homeAssistant.problem.no_temperature",
  no_timer: "homeAssistant.problem.no_timer",
  failed: "homeAssistant.problem.failed",
};

type Field =
  | "address"
  | "token"
  | "notify"
  | "sensor"
  | "script"
  | "heater"
  | "heater_timer";
const FIELDS: Field[] = [
  "address",
  "token",
  "notify",
  "sensor",
  "script",
  "heater",
  "heater_timer",
];
// How long the heater waits for a print, in minutes: what the server takes.
const WAIT = { least: 5, most: 240, usual: 60 };
const EMPTY: Record<Field, string> = {
  address: "",
  token: "",
  notify: "",
  sensor: "",
  script: "",
  heater: "",
  heater_timer: "",
};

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
  const [typed, setTyped] = useState(EMPTY);
  const [doing, setDoing] = useState<"nothing" | "saving" | "removing">(
    "nothing",
  );
  const underWay = useRef(false);
  const firstField = useRef<HTMLInputElement>(null);
  // What came of the last thing asked; `said` has it announced anew.
  const [outcome, setOutcome] = useState<{
    text: TextKey | { failure: unknown };
    wrong: boolean;
    said: number;
  } | null>(null);
  const said = useRef(0);
  const [warmth, setWarmth] = useState<HomeAssistantTrial["temperature"]>(null);

  const [onFile, setOnFile] = useState(false);
  const [wait, setWait] = useState(String(WAIT.usual));

  const { address, notify, sensor, script, heater, heater_timer } =
    data ?? EMPTY;
  useEffect(
    () =>
      setTyped((before) => ({
        ...before,
        address,
        notify,
        sensor,
        script,
        heater,
        heater_timer,
      })),
    [address, notify, sensor, script, heater, heater_timer],
  );
  const keptOnFile = data?.heat_on_file ?? false;
  const keptWait = data?.heat_wait_minutes ?? WAIT.usual;
  useEffect(() => {
    setOnFile(keptOnFile);
    setWait(String(keptWait));
  }, [keptOnFile, keptWait]);
  const heated = typed.heater.trim() !== "";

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
    // Typed once: kept by Mariner from then on.
    setTyped((before) => ({ ...before, token: "" }));
  };

  const save = (event: FormEvent) => {
    event.preventDefault();
    carryOut("saving", async () => {
      const { token, ...others } = typed;
      if (heated && !typed.heater_timer.trim()) {
        tell("homeAssistant.timerNeeded", true);
        return;
      }
      const minutes = Number(wait);
      if (
        heated &&
        onFile &&
        !(
          Number.isInteger(minutes) &&
          minutes >= WAIT.least &&
          minutes <= WAIT.most
        )
      ) {
        tell("homeAssistant.waitNotValid", true);
        return;
      }
      await keep({
        enabled: true,
        // The messages are in the language this page is read in.
        language: lang,
        ...others,
        heat_on_file: heated && onFile,
        ...(heated && onFile ? { heat_wait_minutes: minutes } : {}),
        ...(token.trim() ? { token } : {}),
      });
      const { problem, temperature } = await api.tryHomeAssistant();
      setWarmth(temperature);
      if (problem) tell(PROBLEMS[problem] ?? PROBLEMS.failed, true);
      else
        tell(
          typed.notify ? "homeAssistant.sent" : "homeAssistant.works",
          false,
        );
    });
  };

  const remove = () =>
    carryOut("removing", async () => {
      await keep({ enabled: false, ...EMPTY, heat_on_file: false });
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
          {errorText(error, t, lang)}
        </p>
        <Button variant="outline" onClick={() => refetch()}>
          {t("files.error.retry")}
        </Button>
      </div>
    );
  }

  const { last } = data;
  return (
    <form noValidate onSubmit={save} className="grid gap-4">
      <p className="text-base leading-relaxed text-muted-foreground">
        {t("homeAssistant.intro")}
      </p>
      {!data.prints_followed && (
        <p className="text-base leading-relaxed">
          {t("homeAssistant.notFollowed")}
        </p>
      )}
      {FIELDS.filter((field) => field !== "heater_timer" || heated).map(
        (field) => (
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
              aria-describedby={`home-assistant-${field}-hint`}
              onChange={(event) => {
                const { value } = event.target;
                setTyped((before) => ({ ...before, [field]: value }));
              }}
              className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-1 text-base shadow-sm ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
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
        ),
      )}
      {heated && (
        <>
          <p className="text-base leading-relaxed">
            {t("homeAssistant.heating")}
          </p>
          <label className="flex items-start gap-3 text-base leading-relaxed">
            <input
              type="checkbox"
              checked={onFile}
              onChange={(event) => setOnFile(event.target.checked)}
              className="mt-1 h-5 w-5 shrink-0 accent-primary ring-offset-card focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
            />
            {t("homeAssistant.onFile")}
          </label>
          {onFile && (
            <div className="grid gap-1.5">
              <label
                htmlFor="home-assistant-wait"
                className="text-sm font-medium"
              >
                {t("homeAssistant.wait")}
              </label>
              <input
                id="home-assistant-wait"
                type="number"
                inputMode="numeric"
                min={WAIT.least}
                max={WAIT.most}
                value={wait}
                onChange={(event) => setWait(event.target.value)}
                className="flex h-10 w-28 rounded-md border border-input bg-background px-3 py-1 text-base shadow-sm ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              />
            </div>
          )}
        </>
      )}
      <div className="flex flex-wrap gap-2">
        <Button
          type="submit"
          className="h-auto min-h-10 gap-2 whitespace-normal"
          aria-disabled={doing !== "nothing"}
        >
          {doing === "saving" && (
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
          )}
          {t("homeAssistant.save")}
        </Button>
        {(data.enabled || data.token_set) && (
          <Button
            type="button"
            variant="outline"
            className="h-auto min-h-10 whitespace-normal"
            aria-disabled={doing !== "nothing"}
            onClick={remove}
          >
            {t("homeAssistant.remove")}
          </Button>
        )}
      </div>
      {outcome && (
        <p
          key={outcome.said}
          role={outcome.wrong ? "alert" : "status"}
          className={`text-base leading-relaxed ${outcome.wrong ? "text-danger" : ""}`}
        >
          {typeof outcome.text === "string"
            ? t(outcome.text)
            : errorText(outcome.text.failure, t, lang)}
          {warmth &&
            ` ${t("homeAssistant.warmth", {
              degrees: `${number(warmth.degrees, 1)}\u00a0${warmth.unit}`,
            })}`}
        </p>
      )}
      {data.enabled && last && !outcome && (
        <p className="text-sm leading-relaxed text-muted-foreground">
          {t(
            last.problem ? "homeAssistant.last.failed" : "homeAssistant.last",
            {
              date: formatMoment(lang, last.at),
            },
          )}{" "}
          {last.problem && t(PROBLEMS[last.problem] ?? PROBLEMS.failed)}
        </p>
      )}
    </form>
  );
}
