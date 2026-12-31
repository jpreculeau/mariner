import { useEffect, useId, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { ChevronDown } from "lucide-react";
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
import { ErrorLine, WhatToDo } from "@/components/WhatToDo";
import { APPS_KEY, useApps } from "@/hooks/use-apps";
import { useAccess } from "@/lib/access";
import { api, type AppKey, type AppsAnswer } from "@/lib/api";
import { saidByThePage } from "@/lib/errors";
import { useI18n, type TextKey } from "@/lib/i18n";
import { FIELD } from "@/lib/printerModels";

const PROBLEMS: Record<string, TextKey> = {
  port_clash: "apps.problem.port_clash",
  port_in_use: "apps.problem.port_in_use",
  certificate: "apps.problem.certificate",
};

/** Applications made for OctoPrint that follow the prints of this printer:
 * whether they are answered, at which address, and which ones have a key. */
export function MobileApps() {
  const { t, lang } = useI18n();
  const { fromInternet } = useAccess();
  const queryClient = useQueryClient();
  const { data, error, refetch } = useApps();
  const id = useId();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<unknown>(null);
  const [name, setName] = useState("");
  const [made, setMade] = useState<string | null>(null);
  const [removing, setRemoving] = useState<AppKey | null>(null);
  const gone = useRef(false);
  // The button that was pressed goes with what it changed.
  const place = useRef<HTMLParagraphElement>(null);
  const [goesThere, setGoesThere] = useState(0);
  useEffect(() => {
    if (goesThere) place.current?.focus();
  }, [goesThere]);

  if (fromInternet)
    return <p className="text-base leading-relaxed">{t("apps.localOnly")}</p>;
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

  /** Ask for a change, and show what is so after it. */
  const change = async <Answer extends AppsAnswer>(
    asked: () => Promise<Answer>,
  ): Promise<Answer | null> => {
    if (busy) return null;
    setBusy(true);
    setFailure(null);
    try {
      const now = await asked();
      queryClient.setQueryData<AppsAnswer>(APPS_KEY, now);
      return now;
    } catch (wrong) {
      if (!saidByThePage(wrong)) setFailure(wrong);
      return null;
    } finally {
      setBusy(false);
    }
  };

  const make = async () => {
    const now = await change(() => api.makeAppKey(name.trim()));
    if (!now) return;
    setMade(now.key);
    setName("");
  };

  const remove = async () => {
    if (!removing) return;
    gone.current = !!(await change(() => api.removeAppKey(removing.id)));
    setRemoving(null);
  };

  const takeBack = async (id: string) => {
    // The button goes with it.
    if (await change(() => api.answerApp(id, false)))
      setGoesThere((times) => times + 1);
  };

  const day = (at: number) =>
    new Intl.DateTimeFormat(lang, { dateStyle: "medium" }).format(at * 1000);
  // Somebody said yes: they have a key once they come for it.
  const letIn = data.requests.filter(({ allowed }) => allowed);
  const address = `${data.https ? "https" : "http"}://${location.hostname}:${data.port}`;

  return (
    <div className="grid gap-4">
      <p
        ref={place}
        tabIndex={-1}
        className="text-base leading-relaxed text-muted-foreground focus:outline-none"
      >
        {t("apps.intro")}
      </p>
      <label className="flex min-h-11 items-center gap-3 text-base font-medium">
        <input
          type="checkbox"
          checked={data.enabled}
          aria-disabled={busy}
          onChange={(event) => {
            const enabled = event.target.checked;
            void change(() => api.switchApps(enabled));
          }}
          className="h-5 w-5 shrink-0 accent-primary"
        />
        {t("apps.enabled")}
      </label>
      <div role="status" className="text-base leading-relaxed empty:absolute">
        {data.enabled && data.problem && (
          <p>
            {t(PROBLEMS[data.problem] ?? "apps.problem.other", {
              port: `${data.port}`,
            })}{" "}
            <WhatToDo at="mobile-apps" />
          </p>
        )}
      </div>
      {data.enabled && !data.problem && (
        <>
          <Copied label={t("apps.address")} value={address} />
          <p className="text-base leading-relaxed text-muted-foreground">
            {t("apps.how")} {t(data.https ? "apps.https" : "apps.http")}
          </p>
        </>
      )}

      {data.keys.length + letIn.length > 0 && (
        <h3 className="text-base font-semibold">{t("apps.keys")}</h3>
      )}
      {data.keys.length + letIn.length > 0 && (
        <ul className="grid gap-2">
          {letIn.map(({ id, name }) => (
            <li
              key={id}
              className="flex items-center justify-between gap-3 rounded-md bg-muted px-3 py-2"
            >
              <div className="min-w-0">
                <p className="font-medium [overflow-wrap:anywhere]">{name}</p>
                <p className="text-sm text-muted-foreground">
                  {t("apps.key.letIn")}
                </p>
              </div>
              <Button
                variant="danger"
                size="sm"
                className="shrink-0"
                aria-disabled={busy}
                aria-label={t("apps.key.letIn.remove", { app: name })}
                onClick={() => void takeBack(id)}
              >
                {t("apps.key.remove")}
              </Button>
            </li>
          ))}
          {data.keys.map((key) => (
            <li
              key={key.id}
              className="flex items-center justify-between gap-3 rounded-md bg-muted px-3 py-2"
            >
              <div className="min-w-0">
                <p className="font-medium [overflow-wrap:anywhere]">
                  {key.name}
                </p>
                <p className="text-sm text-muted-foreground">
                  {t("apps.key.given", { date: day(key.given_at) })}{" "}
                  {key.last_used === null
                    ? t("apps.key.unused")
                    : t("apps.key.used", { date: day(key.last_used) })}
                </p>
              </div>
              <Button
                variant="danger"
                size="sm"
                className="shrink-0"
                aria-label={t("apps.key.remove.named", { app: key.name })}
                onClick={() => setRemoving(key)}
              >
                {t("apps.key.remove")}
              </Button>
            </li>
          ))}
        </ul>
      )}

      {made !== null ? (
        <div className="grid justify-items-start gap-2">
          <Copied label={t("apps.key.made")} value={made} autoFocus />
          <p className="text-sm leading-relaxed text-muted-foreground">
            {t("apps.key.made.hint")}
          </p>
          <Button
            variant="secondary"
            onClick={() => {
              setMade(null);
              setGoesThere((times) => times + 1);
            }}
          >
            {t("apps.key.made.done")}
          </Button>
        </div>
      ) : (
        data.enabled &&
        data.keys.length < data.most && (
          <details className="group">
            <summary className="flex min-h-11 w-fit cursor-pointer list-none items-center gap-1 rounded-lg text-base focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
              {t("apps.key.wanted")}
              <ChevronDown
                className="h-4 w-4 shrink-0 group-open:rotate-180"
                aria-hidden
              />
            </summary>
            <form
              className="mt-1 grid gap-1.5"
              onSubmit={(event) => {
                event.preventDefault();
                void make();
              }}
            >
              <label htmlFor={`${id}name`} className="text-base font-medium">
                {t("apps.key.name")}
              </label>
              <div className="flex flex-wrap gap-2">
                <input
                  id={`${id}name`}
                  value={name}
                  required
                  maxLength={40}
                  autoComplete="off"
                  onChange={(event) => setName(event.target.value)}
                  className={`${FIELD} min-w-48 flex-1`}
                />
                <Button type="submit" variant="secondary" aria-disabled={busy}>
                  {t("apps.key.make")}
                </Button>
              </div>
            </form>
          </details>
        )
      )}
      {failure !== null && (
        <p role="alert" className="text-base text-danger">
          <ErrorLine error={failure} />
        </p>
      )}

      <Dialog
        open={removing !== null}
        onOpenChange={(open) => !open && setRemoving(null)}
      >
        <DialogContent
          className="sm:max-w-md"
          onCloseAutoFocus={(event) => {
            // The button that opened it goes with the key.
            if (!gone.current) return;
            gone.current = false;
            event.preventDefault();
            place.current?.focus();
          }}
        >
          <DialogHeader>
            <DialogTitle className="[overflow-wrap:anywhere]">
              {t("apps.key.remove.title", { app: removing?.name ?? "" })}
            </DialogTitle>
            <DialogDescription className="text-base leading-relaxed">
              {t("apps.key.remove.text")}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              variant="secondary"
              autoFocus
              onClick={() => setRemoving(null)}
            >
              {t("common.cancel")}
            </Button>
            <Button
              variant="destructive"
              aria-disabled={busy}
              onClick={() => void remove()}
            >
              {t("apps.key.remove")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

/** What is to be typed in the application, with a button to copy it. */
function Copied({
  label,
  value,
  autoFocus,
}: {
  label: string;
  value: string;
  autoFocus?: boolean;
}) {
  const { t } = useI18n();
  const id = useId();
  const shown = useRef<HTMLElement>(null);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(value);
    } catch {
      // That is for a page over HTTPS alone. The older way copies what is
      // selected, on any page.
      if (shown.current) getSelection()?.selectAllChildren(shown.current);
      if (!document.execCommand?.("copy")) {
        toast.error(t("apps.notCopied"));
        return;
      }
    }
    toast.success(t("apps.copied"));
  };
  return (
    <div className="grid w-full gap-1.5">
      <p id={id} className="text-base font-medium">
        {label}
      </p>
      <div className="flex flex-wrap items-center gap-2">
        <code
          ref={shown}
          className="min-w-60 flex-1 select-all rounded-md bg-muted px-3 py-2 font-mono text-sm [overflow-wrap:anywhere]"
        >
          {value}
        </code>
        <Button
          type="button"
          variant="secondary"
          autoFocus={autoFocus}
          aria-describedby={id}
          onClick={copy}
        >
          {t("apps.copy")}
        </Button>
      </div>
    </div>
  );
}
