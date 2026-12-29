import { useEffect, useRef, useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ErrorLine } from "@/components/WhatToDo";
import { api, type MqttLink, type MqttProblem } from "@/lib/api";
import { useAccess } from "@/lib/access";
import { saidByThePage } from "@/lib/errors";
import { formatMoment, useI18n, type TextKey } from "@/lib/i18n";

const KEY = ["mqtt"];
const PROBLEMS: Record<MqttProblem, TextKey> = {
  unreachable: "mqtt.problem.unreachable",
  no_answer: "mqtt.problem.no_answer",
  certificate: "mqtt.problem.certificate",
  not_secured: "mqtt.problem.not_secured",
  refused: "mqtt.problem.refused",
};
const problemText = (problem: string): TextKey =>
  PROBLEMS[problem as MqttProblem] ?? "mqtt.problem.failed";

type Field = "host" | "port" | "user" | "password" | "topic";
type Ticked = "secured" | "discovery" | "matterbridge";
type Typed = Record<Field, string> & Record<Ticked, boolean>;
const typedOf = (link: MqttLink): Typed => ({
  host: link.host,
  port: String(link.port),
  user: link.user,
  // Typed once: kept by Meepearl from then on, and never told again.
  password: "",
  topic: link.topic,
  secured: link.secured,
  discovery: link.discovery,
  matterbridge: link.matterbridge,
});

/** The link to an MQTT broker, from the local network alone. */
export function Mqtt() {
  const { t } = useI18n();
  const { fromInternet } = useAccess();
  const { data, error, refetch } = useQuery({
    queryKey: KEY,
    queryFn: () => api.mqtt(),
    enabled: !fromInternet,
    staleTime: 0,
  });
  if (fromInternet)
    return <p className="text-base leading-relaxed">{t("mqtt.localOnly")}</p>;
  if (data) return <Link link={data} />;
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

function Link({ link }: { link: MqttLink }) {
  const { t, lang } = useI18n();
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(link.enabled);
  const [typed, setTyped] = useState(() => typedOf(link));
  const [doing, setDoing] = useState<"saving" | "removing" | null>(null);
  const underWay = useRef(false);
  const firstField = useRef<HTMLInputElement>(null);
  // The button that was pressed is gone, or goes with the link it removed.
  const [goesTo, setGoesTo] = useState(0);
  useEffect(() => {
    if (goesTo) firstField.current?.focus();
  }, [goesTo]);
  const [outcome, setOutcome] = useState<{
    text: TextKey | { failure: unknown };
    wrong: boolean;
  } | null>(null);
  const busy = doing !== null;

  const carryOut = async (
    what: "saving" | "removing",
    act: () => Promise<TextKey>,
  ) => {
    if (underWay.current) return;
    underWay.current = true;
    setDoing(what);
    setOutcome(null);
    try {
      const text = await act();
      setOutcome({ text, wrong: text.startsWith("mqtt.problem.") });
    } catch (failure) {
      if (!saidByThePage(failure))
        setOutcome({ text: { failure }, wrong: true });
    } finally {
      underWay.current = false;
      setDoing(null);
    }
  };
  const keep = async (changes: Parameters<typeof api.saveMqtt>[0]) => {
    const kept = await api.saveMqtt(changes);
    queryClient.setQueryData<MqttLink>(KEY, kept);
    setTyped(typedOf(kept));
  };

  const save = (event: FormEvent) => {
    event.preventDefault();
    const { password, port, ...names } = typed;
    const number = Number(port);
    const isPort = Number.isInteger(number) && number >= 1 && number <= 65535;
    if (!names.host.trim() || !isPort) {
      if (!busy) setOutcome({ text: "mqtt.addressNeeded", wrong: true });
      return;
    }
    carryOut("saving", async () => {
      await keep({
        ...names,
        port: number,
        enabled: true,
        // Its names elsewhere are in the language this page is read in.
        language: lang,
        ...(password ? { password } : {}),
        // No user, no password either.
        ...(names.user.trim() ? {} : { password: "" }),
      });
      const { problem } = await api.tryMqtt();
      return problem ? problemText(problem) : "mqtt.works";
    });
  };
  const remove = () =>
    carryOut("removing", async () => {
      await keep({ enabled: false, host: "", user: "", password: "" });
      setGoesTo((times) => times + 1);
      return "mqtt.removed";
    });

  // It is given to no other broker than the one it was typed for.
  const isSame =
    typed.host.trim() === link.host &&
    typed.port === String(link.port) &&
    typed.secured === link.secured;
  const drawn = (field: Field) => {
    const id = `mqtt-${field}`;
    return (
      <div className="grid gap-1.5">
        <label htmlFor={id} className="text-sm font-medium">
          {t(`mqtt.${field}`)}
        </label>
        <input
          ref={field === "host" ? firstField : undefined}
          id={id}
          type={field === "password" ? "password" : "text"}
          inputMode={field === "port" ? "numeric" : undefined}
          // Not a password of this page's: a browser is not to fill one in.
          autoComplete={field === "password" ? "new-password" : "off"}
          autoCapitalize="none"
          spellCheck={false}
          value={typed[field]}
          readOnly={busy}
          aria-describedby={`${id}-hint`}
          onChange={({ target: { value } }) =>
            setTyped((before) => ({ ...before, [field]: value }))
          }
          className={`flex h-11 rounded-lg border border-input bg-background px-4 py-1 text-base ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${field === "port" ? "w-28" : "w-full"}`}
        />
        <p
          id={`${id}-hint`}
          className="text-sm leading-relaxed text-muted-foreground"
        >
          {t(
            field === "password" && link.password_set
              ? isSame
                ? "mqtt.password.kept"
                : "mqtt.password.again"
              : `mqtt.${field}.hint`,
          )}
        </p>
      </div>
    );
  };
  const tick = (field: Ticked) => (
    <label className="flex min-h-11 items-center gap-3 text-base leading-relaxed">
      <input
        type="checkbox"
        checked={typed[field]}
        aria-disabled={busy}
        onChange={({ target: { checked } }) =>
          !busy &&
          setTyped((before) => ({
            ...before,
            [field]: checked,
            // The usual port of each, unless another was typed.
            ...(field === "secured" &&
            before.port === (checked ? "1883" : "8883")
              ? { port: checked ? "8883" : "1883" }
              : {}),
          }))
        }
        className="h-5 w-5 shrink-0 accent-signal-ink ring-offset-card focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 aria-disabled:opacity-50"
      />
      {t(`mqtt.${field}`)}
    </label>
  );
  const { last } = link;

  return (
    <form
      noValidate
      onSubmit={save}
      onChange={() => setOutcome((was) => (was?.wrong ? was : null))}
      className="grid gap-4"
    >
      <p className="text-base leading-relaxed text-muted-foreground">
        {t("mqtt.intro")}
      </p>
      {!open ? (
        <div>
          <Button
            type="button"
            variant="secondary"
            onClick={() => {
              setOpen(true);
              setGoesTo((times) => times + 1);
            }}
          >
            {t("mqtt.setUp")}
          </Button>
        </div>
      ) : (
        <>
          {!link.prints_followed && (
            <p className="text-base leading-relaxed">
              {t("homeAssistant.notFollowed")}
            </p>
          )}
          {drawn("host")}
          {drawn("port")}
          {tick("secured")}
          {drawn("user")}
          {drawn("password")}
          {drawn("topic")}
          {tick("discovery")}
          {tick("matterbridge")}
          <div className="buttons gap-3">
            <Button type="submit" className="gap-2" aria-disabled={busy}>
              {doing === "saving" && (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
              )}
              {t("homeAssistant.save")}
            </Button>
            {link.enabled && (
              <Button
                type="button"
                variant="danger"
                aria-disabled={busy}
                onClick={remove}
              >
                {t("homeAssistant.remove")}
              </Button>
            )}
          </div>
        </>
      )}
      <p
        // Announced as it comes.
        role={outcome?.wrong ? "alert" : "status"}
        className={`text-base leading-relaxed empty:absolute ${outcome?.wrong ? "text-danger" : ""}`}
      >
        {outcome &&
          (typeof outcome.text === "string" ? (
            t(outcome.text)
          ) : (
            <ErrorLine error={outcome.text.failure} />
          ))}
      </p>
      {link.enabled && last?.problem && !outcome && (
        <p className="text-sm leading-relaxed text-muted-foreground">
          {t("homeAssistant.last.failed", {
            date: formatMoment(lang, last.at),
          })}{" "}
          {t(problemText(last.problem))}
        </p>
      )}
    </form>
  );
}
