import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type Ref,
  type ReactNode,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import { ChevronDown, Wrench } from "lucide-react";
import { Link } from "react-router";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { toast } from "@/components/ui/sonner";
import { focusContent } from "@/hooks/use-focus-within";
import { UPKEEP, useUpkeep } from "@/hooks/use-upkeep";
import {
  api,
  type Upkeep as UpkeepNow,
  type UpkeepChange,
  type UpkeepPart,
} from "@/lib/api";
import { ErrorLine } from "@/components/WhatToDo";
import { saidByThePage } from "@/lib/errors";
import { formatMoment, useI18n } from "@/lib/i18n";
import { formatCount } from "@/lib/i18n/core";
import { FIELD } from "@/lib/printerModels";
import { cn } from "@/lib/utils";

/** Hours as they are read: with a decimal while there are few of them. */
function useHours() {
  const { number } = useI18n();
  return (secs: number) => {
    const hours = secs / 3600;
    return `${number(hours, hours < 10 ? 1 : 0)}\u00a0h`;
  };
}

/** Notes something of a part, once however often it is pressed. */
function useSay(id: UpkeepPart["id"]) {
  const { t, lang } = useI18n();
  const queryClient = useQueryClient();
  const underWay = useRef(false);
  const [busy, setBusy] = useState(false);
  const [wrong, setWrong] = useState<ReactNode>(null);
  const [done, setDone] = useState<string | null>(null);
  const refuse = (why: string) => {
    setDone(null);
    setWrong(why);
  };
  /** Whether it was noted. */
  const say = async (change: UpkeepChange, then: string) => {
    if (underWay.current) return false;
    underWay.current = true;
    setBusy(true);
    setWrong(null);
    setDone(null);
    try {
      const now = await api.noteUpkeep(id, change);
      queryClient.setQueryData<UpkeepNow>(UPKEEP, now);
      setDone(then);
      return true;
    } catch (failure) {
      if (!saidByThePage(failure)) setWrong(<ErrorLine error={failure} />);
      return false;
    } finally {
      underWay.current = false;
      setBusy(false);
    }
  };
  return { say, busy, done, wrong, refuse };
}

type Say = ReturnType<typeof useSay>["say"];

/** Once somebody has been to see: it is still good, or it was changed. */
function Seen({
  part: { id, due },
  say,
  busy,
  changed,
}: {
  part: UpkeepPart;
  say: Say;
  busy: boolean;
  changed?: Ref<HTMLButtonElement>;
}) {
  const { t, date } = useI18n();
  const about = (what: string) => `${what} (${t(`upkeep.${id}`)})`;
  return (
    <>
      {due && (
        <Button
          variant="secondary"
          aria-disabled={busy}
          aria-label={about(t("upkeep.good"))}
          onClick={() => say({ good: true }, t("upkeep.good.noted"))}
        >
          {t("upkeep.good")}
        </Button>
      )}
      <Button
        ref={changed}
        variant="secondary"
        aria-disabled={busy}
        aria-label={about(t("upkeep.isChanged"))}
        onClick={() =>
          say(
            { changed: true },
            t("upkeep.changed", { date: date(Date.now() / 1000) }),
          )
        }
      >
        {t("upkeep.isChanged")}
      </Button>
    </>
  );
}

function Part({ part }: { part: UpkeepPart }) {
  const { t, lang, date } = useI18n();
  const hours = useHours();
  const { id, used, secs, since, limit, unknown } = part;
  const [typed, setTyped] = useState("");
  const kept = limit === null ? "" : String(limit);
  useEffect(() => setTyped(kept), [kept]);
  const [mistyped, setMistyped] = useState(false);
  const { say, busy, done, wrong, refuse } = useSay(id);
  const field = useRef<HTMLInputElement>(null);
  const changed = useRef<HTMLButtonElement>(null);
  const reminder = useRef<HTMLDetailsElement>(null);

  const save = (event: FormEvent) => {
    event.preventDefault();
    // As this page writes them: 30,000 in English, 30 000 in French.
    const grouped = lang === "en" && /^\d{1,3}(,\d{3})+$/.test(typed.trim());
    const given = typed.replace(grouped ? /[\s,]/g : /\s/g, "");
    if (given && !/^[1-9]\d{0,5}$/.test(given)) {
      refuse(t("upkeep.limit.wrong"));
      setMistyped(true);
      field.current?.focus();
      return;
    }
    say({ limit: given ? Number(given) : null }, t("upkeep.saved")).then(
      (kept) => {
        if (!kept || !reminder.current) return;
        reminder.current.open = false;
        reminder.current.querySelector("summary")?.focus();
      },
    );
  };

  // Without a filter there is nothing to change: how long the fan ran is
  // all there is to say.
  const followed = id !== "filter" || limit !== null || part.changed;
  const amount = id === "film" ? formatCount(lang, used) : hours(used);
  const remindAt = part.remind_at;
  // The film is counted in layers; the others in seconds, against hours.
  const worn = limit === null ? null : (100 * used) / (part.remind_at || 1);
  return (
    <li className="grid gap-3 py-4 first:pt-0 last:pb-0">
      <h3 className="text-base">{t(`upkeep.${id}`)}</h3>
      {/* Said in words just below, and by the notice once it is over. */}
      {worn !== null && (
        <Progress
          value={Math.min(100, worn)}
          aria-hidden
          className={cn(
            "gauge h-2.5",
            part.due && "[&>*]:border-warning [&>*]:bg-warning",
          )}
        />
      )}
      <div className="grid gap-1 text-base leading-relaxed">
        <p>
          {t(`upkeep.${id}.used`, { amount })}
          {id === "film" &&
            ` ${t("upkeep.film.hours", { hours: hours(secs) })}`}
          {since !== null &&
            ` ${t(part.changed ? "upkeep.since.changed" : "upkeep.since", { date: date(since) })}`}
        </p>
        {part.changed && id === "filter" && (
          <p>{t("upkeep.filter.total", { amount: hours(part.total) })}</p>
        )}
        {remindAt !== null && (
          <p>
            {t("upkeep.remindAt", {
              limit:
                id === "film"
                  ? t("upkeep.film.used", {
                      amount: formatCount(lang, remindAt),
                    })
                  : hours(remindAt),
            })}
          </p>
        )}
        {!part.changed && followed && (
          <p className="text-sm text-muted-foreground">
            {t("upkeep.before.unknown")}
          </p>
        )}
        {part.while_printing && (
          <p className="text-sm text-muted-foreground">
            {t("upkeep.whilePrinting")}
          </p>
        )}
        {unknown > 0 && (
          <p className="text-sm text-muted-foreground">
            {id === "screen"
              ? t("upkeep.screen.unknown", {
                  count: formatCount(lang, unknown),
                })
              : t("upkeep.filter.unknown", { amount: hours(unknown) })}
          </p>
        )}
        {part.counted_to !== null && (
          <p className="text-sm text-muted-foreground">
            {t("upkeep.filter.countedTo", {
              date: formatMoment(lang, part.counted_to),
            })}
          </p>
        )}
        {part.due && <p className="font-medium">{t(`upkeep.${id}.due`)}</p>}
      </div>
      {followed && (
        <div className="flex flex-wrap gap-2">
          <Seen part={part} say={say} busy={busy} changed={changed} />
          {part.can_undo && (
            <Button
              variant="ghost"
              aria-label={`${t("upkeep.undo")} (${t(`upkeep.${id}`)})`}
              aria-disabled={busy}
              onClick={() =>
                say({ undo: true }, t("upkeep.undone")).then(
                  // That button goes with what it took back.
                  (kept) => kept && changed.current?.focus(),
                )
              }
            >
              {t("upkeep.undo")}
            </Button>
          )}
        </div>
      )}
      <details ref={reminder} className="group">
        <summary className="flex min-h-11 w-fit cursor-pointer list-none items-center gap-1 rounded-lg text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
          <span aria-hidden>
            {t(limit === null ? "upkeep.reminder.set" : "upkeep.reminder.edit")}
          </span>
          <span className="sr-only">
            {`${t(limit === null ? "upkeep.reminder.set" : "upkeep.reminder.edit")} (${t(`upkeep.${id}`)})`}
          </span>
          <ChevronDown className="h-4 w-4 group-open:rotate-180" aria-hidden />
        </summary>
        <form noValidate onSubmit={save} className="grid gap-1.5">
          <label htmlFor={`upkeep-${id}`} className="text-sm font-medium">
            {t(`upkeep.${id}.limit`)}
          </label>
          <div className="flex flex-wrap gap-2">
            <input
              id={`upkeep-${id}`}
              ref={field}
              inputMode="numeric"
              autoComplete="off"
              value={typed}
              aria-invalid={mistyped}
              aria-describedby={`upkeep-${id}-hint`}
              onChange={(event) => {
                setTyped(event.target.value);
                setMistyped(false);
              }}
              className={`${FIELD} w-32`}
            />
            <Button type="submit" variant="secondary" aria-disabled={busy}>
              {t("upkeep.save")}
            </Button>
          </div>
          <p
            id={`upkeep-${id}-hint`}
            className="text-sm leading-relaxed text-muted-foreground"
          >
            {t(`upkeep.${id}.limit.hint`)}
          </p>
        </form>
      </details>
      {/* There before it has anything to say, so that it is read out. */}
      <p role="status" className="text-sm leading-relaxed empty:absolute">
        {done}
      </p>
      {wrong && (
        <p role="alert" className="text-base leading-relaxed text-danger">
          {wrong}
        </p>
      )}
    </li>
  );
}

/** What wears, in the settings. */
export function Upkeep() {
  const { t, lang } = useI18n();
  const { data, error, refetch } = useUpkeep();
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
  return (
    <div className="grid gap-4">
      <p className="text-base leading-relaxed text-muted-foreground">
        {t(data.parts.length ? "upkeep.intro" : "upkeep.notFollowed")}
      </p>
      {data.parts.length > 0 && (
        <ul className="signals divide-y">
          {data.parts.map((part) => (
            <Part key={part.id} part={part} />
          ))}
        </ul>
      )}
    </div>
  );
}

/** What somebody asked to be reminded of, and what they found. */
function Due({ part }: { part: UpkeepPart }) {
  const { t } = useI18n();
  const { say, busy, wrong } = useSay(part.id);
  return (
    <div className="grid gap-3">
      <p>{t(`upkeep.${part.id}.due`)}</p>
      <div className="flex flex-wrap gap-2">
        <Seen
          part={part}
          busy={busy}
          say={async (change, then) => {
            const noted = await say(change, then);
            // This goes with what it reminded of.
            if (noted) {
              toast.success(then);
              focusContent();
            }
            return noted;
          }}
        />
      </div>
      {wrong && (
        <p role="alert" className="text-danger">
          {wrong}
        </p>
      )}
    </div>
  );
}

/** On the dashboard, what somebody asked to be reminded of. */
export function UpkeepDue() {
  const { t } = useI18n();
  const { data } = useUpkeep();
  const due = data?.parts.filter((part) => part.due) ?? [];
  if (!due.length) return null;
  return (
    <section aria-label={t("upkeep.title")} className="card flex gap-3 p-4.5">
      <Wrench
        className="mt-1 h-4 w-4 shrink-0 text-muted-foreground"
        aria-hidden
      />
      <div className="grid min-w-0 gap-4 text-base leading-relaxed">
        {due.map((part) => (
          <Due key={part.id} part={part} />
        ))}
        <Link
          to="/settings/upkeep"
          className="inline-flex min-h-11 items-center justify-self-start text-sm underline underline-offset-4"
        >
          {t("upkeep.open")}
        </Link>
      </div>
    </section>
  );
}

/** Before a print: whether the film will have done, during it, as much as
 * somebody asked to be reminded after. */
export function FilmNotice({ layers }: { layers: number }) {
  const { t, lang } = useI18n();
  const { data } = useUpkeep();
  const film = data?.parts.find((part) => part.id === "film");
  if (!film || film.remind_at === null || film.used + layers < film.remind_at) {
    return null;
  }
  return (
    <p className="text-sm leading-relaxed">
      {film.due
        ? t("upkeep.film.due")
        : t("upkeep.film.during", { limit: formatCount(lang, film.remind_at) })}
    </p>
  );
}
