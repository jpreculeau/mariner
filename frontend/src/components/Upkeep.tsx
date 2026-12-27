import { useEffect, useRef, useState, type FormEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Wrench } from "lucide-react";
import { Link } from "react-router";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { UPKEEP, useUpkeep } from "@/hooks/use-upkeep";
import {
  api,
  type Upkeep as UpkeepNow,
  type UpkeepChange,
  type UpkeepPart,
} from "@/lib/api";
import { errorText, saidByThePage } from "@/lib/errors";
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

function Part({ part }: { part: UpkeepPart }) {
  const { t, lang, date } = useI18n();
  const hours = useHours();
  const queryClient = useQueryClient();
  const { id, used, secs, since, limit, unknown } = part;
  const [typed, setTyped] = useState("");
  const kept = limit === null ? "" : String(limit);
  useEffect(() => setTyped(kept), [kept]);
  const underWay = useRef(false);
  const [busy, setBusy] = useState(false);
  const [wrong, setWrong] = useState<string | null>(null);
  const [mistyped, setMistyped] = useState(false);
  const [done, setDone] = useState<string | null>(null);
  const field = useRef<HTMLInputElement>(null);
  const changed = useRef<HTMLButtonElement>(null);

  const say = async (change: UpkeepChange, then: string) => {
    if (underWay.current) return;
    underWay.current = true;
    setBusy(true);
    setWrong(null);
    setDone(null);
    try {
      const now = await api.noteUpkeep(id, change);
      queryClient.setQueryData<UpkeepNow>(UPKEEP, now);
      setDone(then);
      // That button goes with what it took back.
      if ("undo" in change) changed.current?.focus();
    } catch (failure) {
      if (!saidByThePage(failure)) setWrong(errorText(failure, t, lang));
    } finally {
      underWay.current = false;
      setBusy(false);
    }
  };

  const save = (event: FormEvent) => {
    event.preventDefault();
    // As this page writes them: 30,000 in English, 30 000 in French.
    const grouped = lang === "en" && /^\d{1,3}(,\d{3})+$/.test(typed.trim());
    const given = typed.replace(grouped ? /[\s,]/g : /\s/g, "");
    if (given && !/^[1-9]\d{0,5}$/.test(given)) {
      setDone(null);
      setWrong(t("upkeep.limit.wrong"));
      setMistyped(true);
      field.current?.focus();
      return;
    }
    say({ limit: given ? Number(given) : null }, t("upkeep.saved"));
  };

  // Without a filter there is nothing to change: how long the fan ran is
  // all there is to say.
  const followed = id !== "filter" || limit !== null || part.changed;
  const amount = id === "film" ? formatCount(lang, used) : hours(used);
  // The film is counted in layers; the others in seconds, against hours.
  const worn =
    limit === null
      ? null
      : (100 * used) / (id === "film" ? limit : limit * 3600);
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
      {followed && (
        <div className="flex flex-wrap gap-2">
          <Button
            ref={changed}
            variant="secondary"
            className="h-auto min-h-11 whitespace-normal"
            aria-disabled={busy}
            onClick={() =>
              say(
                { changed: true },
                t("upkeep.changed", { date: date(Date.now() / 1000) }),
              )
            }
          >
            {t(`upkeep.${id}.changed`)}
          </Button>
          {part.can_undo && (
            <Button
              variant="ghost"
              className="h-auto min-h-11 whitespace-normal"
              aria-label={`${t("upkeep.undo")} (${t(`upkeep.${id}`)})`}
              aria-disabled={busy}
              onClick={() => say({ undo: true }, t("upkeep.undone"))}
            >
              {t("upkeep.undo")}
            </Button>
          )}
        </div>
      )}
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
          {errorText(error, t, lang)}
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

/** On the dashboard, what somebody asked to be reminded of. */
export function UpkeepDue() {
  const { t } = useI18n();
  const { data } = useUpkeep();
  const due = data?.parts.filter((part) => part.due) ?? [];
  if (!due.length) return null;
  return (
    <section aria-label={t("upkeep.title")} className="flex gap-3 card p-5">
      <Wrench
        className="mt-1 h-4 w-4 shrink-0 text-muted-foreground"
        aria-hidden
      />
      <div className="grid gap-1 text-base leading-relaxed">
        {due.map(({ id }) => (
          <p key={id}>{t(`upkeep.${id}.due`)}</p>
        ))}
        <Link
          to="/settings#upkeep"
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
  if (!film || film.limit === null || film.used + layers < film.limit) {
    return null;
  }
  return (
    <p className="text-sm leading-relaxed">
      {film.due
        ? t("upkeep.film.due")
        : t("upkeep.film.during", { limit: formatCount(lang, film.limit) })}
    </p>
  );
}
