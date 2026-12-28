import { useRef, useState, type FormEvent } from "react";
import { Loader2 } from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { api, type Resins as ResinsHeld } from "@/lib/api";
import { ErrorLine } from "@/components/WhatToDo";
import { saidByThePage } from "@/lib/errors";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const KEY = ["resins"];
const GREY = "#808080";

/** The resins there are, and a way to change them, one thing at a time. */
function useResins() {
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: KEY, queryFn: () => api.resins() });
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<unknown>(null);
  // Known at once, where `busy` is only once the page is drawn again.
  const underWay = useRef(false);
  // One thing after another, in the order they were asked for.
  const line = useRef<Promise<unknown>>(Promise.resolve());
  const carryOut = async (act: () => Promise<ResinsHeld>) => {
    underWay.current = true;
    setBusy(true);
    setFailure(null);
    try {
      queryClient.setQueryData<ResinsHeld>(KEY, await act());
      return true;
    } catch (error) {
      setFailure(error);
      // It may have been removed from another page.
      queryClient.invalidateQueries({ queryKey: KEY });
      return false;
    } finally {
      underWay.current = false;
      setBusy(false);
    }
  };
  const change = async (act: () => Promise<ResinsHeld>): Promise<boolean> => {
    if (underWay.current) return false;
    const done = carryOut(act);
    line.current = done;
    return done;
  };

  // The one picked is shown at once. Of several picked while Meepearl is
  // answering, the last one is sent.
  const [picked, setPicked] = useState<{ name: string | null } | null>(null);
  const toSend = useRef<typeof picked>(null);
  const pick = (name: string | null) => {
    toSend.current = { name };
    setPicked(toSend.current);
    line.current = line.current.then(async () => {
      const next = toSend.current;
      if (!next) return;
      toSend.current = null;
      await carryOut(() => api.resinInVat(next.name));
      if (!toSend.current) setPicked(null);
    });
  };
  const inVat = picked ? picked.name : (query.data?.in_vat ?? null);
  return { ...query, inVat, busy, failure, change, pick };
}

function Failure({ failure }: { failure: unknown }) {
  const { t, lang } = useI18n();
  if (!failure || saidByThePage(failure)) return null;
  return (
    <p role="alert" className="text-sm leading-relaxed text-danger">
      <ErrorLine error={failure} />
    </p>
  );
}

function VatSelect({
  id,
  held,
  inVat,
  pick,
  className,
}: {
  id: string;
  held: ResinsHeld;
  inVat: string | null;
  pick: (name: string | null) => void;
  className: string;
}) {
  const { t } = useI18n();
  return (
    <div className="grid min-w-0 gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {t("resins.inVat")}
      </label>
      <select
        id={id}
        // Told by its place, so that no name can be taken for "not said".
        value={held.resins.findIndex(({ name }) => name === inVat)}
        onChange={(event) => {
          const picked = held.resins[Number(event.target.value)];
          pick(picked?.name ?? null);
        }}
        className={cn(
          "w-full min-w-0 rounded-md border border-input bg-background px-3 py-1 shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          className,
        )}
      >
        <option value={-1}>{t("resins.notSaid")}</option>
        {held.resins.map(({ name }, place) => (
          <option key={name} value={place}>
            {name}
          </option>
        ))}
      </select>
    </div>
  );
}

/**
 * Which resin is in the vat, where some were added: it stays so from one
 * print to the next, and is only touched when the vat is filled with another.
 */
export function VatResin({ last }: { last: string | null | undefined }) {
  const { t } = useI18n();
  const { data, inVat, failure, pick } = useResins();
  if (!data?.resins.length) return null;
  return (
    <div className="grid min-w-0 gap-1.5">
      <VatSelect
        id="vat-resin"
        held={data}
        inVat={inVat}
        pick={pick}
        className="h-11 text-base"
      />
      {/* There before it has anything to say, so that it is read out. */}
      <p
        role="status"
        className="text-sm text-muted-foreground [overflow-wrap:anywhere] empty:absolute"
      >
        {last && last !== inVat ? t("resins.last", { name: last }) : ""}
      </p>
      <Failure failure={failure} />
    </div>
  );
}

/** The part of the settings where resins are added and removed. */
export function Resins() {
  const { t, lang } = useI18n();
  const { data, inVat, error, refetch, busy, failure, change, pick } =
    useResins();
  const [name, setName] = useState("");
  const [colour, setColour] = useState(GREY);
  const nameRef = useRef<HTMLInputElement>(null);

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

  const add = async (event: FormEvent) => {
    event.preventDefault();
    if (!name.trim()) return;
    if (await change(() => api.addResin(name.trim(), colour))) {
      setName("");
      setColour(GREY);
    }
    nameRef.current?.focus();
  };

  return (
    <div className="grid gap-4">
      <p className="text-base leading-relaxed text-muted-foreground">
        {t("resins.intro")}
      </p>
      {data.resins.length > 0 && (
        <>
          <VatSelect
            id="settings-vat-resin"
            held={data}
            inVat={inVat}
            pick={pick}
            className="h-11 text-base"
          />
          <ul className="divide-y rounded-md border">
            {data.resins.map((resin) => (
              <li
                key={resin.name}
                className="flex flex-wrap items-center gap-3 px-3 py-2 text-base"
              >
                <span
                  className="h-5 w-5 shrink-0 rounded-full border"
                  style={{ backgroundColor: resin.colour }}
                  aria-hidden
                />
                <span className="min-w-0 flex-1 basis-32 [overflow-wrap:anywhere]">
                  {resin.name}
                </span>
                <Button
                  variant="secondary"
                  size="sm"
                  aria-label={t("resins.remove.named", { name: resin.name })}
                  aria-disabled={busy}
                  onClick={async () => {
                    // The button goes with the resin it removes.
                    if (await change(() => api.removeResin(resin.name)))
                      nameRef.current?.focus();
                  }}
                >
                  {t("resins.remove")}
                </Button>
              </li>
            ))}
          </ul>
        </>
      )}
      <form onSubmit={add} className="grid gap-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="grid min-w-0 flex-1 basis-48 gap-1.5">
            <label htmlFor="resin-name" className="text-sm font-medium">
              {t("resins.name")}
            </label>
            <input
              id="resin-name"
              ref={nameRef}
              value={name}
              maxLength={60}
              autoComplete="off"
              onChange={(event) => setName(event.target.value)}
              className="flex h-11 w-full rounded-lg border border-input bg-background px-4 py-1 text-base ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
          </div>
          <div className="grid gap-1.5">
            <label htmlFor="resin-colour" className="text-sm font-medium">
              {t("resins.colour")}
            </label>
            <input
              id="resin-colour"
              type="color"
              value={colour}
              onChange={(event) => setColour(event.target.value)}
              className="h-11 w-16 rounded-sm border border-input bg-background p-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
          </div>
        </div>
        <Failure failure={failure} />
        <div>
          <Button
            type="submit"
            variant="secondary"
            className="gap-2"
            disabled={!name.trim()}
            aria-disabled={busy}
          >
            {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
            {t("resins.add")}
          </Button>
        </div>
      </form>
    </div>
  );
}
