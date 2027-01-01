import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Smartphone } from "lucide-react";
import { Button } from "@/components/ui/button";
import { toast } from "@/components/ui/sonner";
import { APPS_KEY, useApps } from "@/hooks/use-apps";
import { focusContent, useFocusWithin } from "@/hooks/use-focus-within";
import { api, type AppRequest, type AppsAnswer } from "@/lib/api";
import { errorText, saidByThePage } from "@/lib/errors";
import { helpForError } from "@/lib/help";
import { useI18n } from "@/lib/i18n";

// Where the name goes in a sentence.
const NAME = "\u0000";
// The one message that says that something is asked.
const NOTICE = "app-requests";
// A question moves the page down as it comes: a tap that was on its way to
// something else is no answer.
const SETTLED_MS = 1000;

/** The applications that ask to follow the prints, on whichever page is
 * shown: none has a key before somebody says yes here. */
export function AppRequests() {
  const { t, lang } = useI18n();
  const queryClient = useQueryClient();
  const { data } = useApps();
  const [busy, setBusy] = useState(false);
  const requests = (data?.requests ?? []).filter(({ allowed }) => !allowed);

  // The button that had focus goes with a question that is too old.
  const focus = useFocusWithin();
  const place = useRef<HTMLDivElement>(null);
  const known = useRef<string[]>([]);
  /** To what is still asked, or to the page: not past a question. */
  const moveOn = (left: number) =>
    left ? place.current?.focus() : focusContent();
  const ids = requests.map(({ id }) => id).join(" ");
  useEffect(() => {
    if (focus.lost()) {
      moveOn(requests.length);
      focus.forget();
    }
    const newest = requests.filter(({ id }) => !known.current.includes(id));
    known.current = requests.map(({ id }) => id);
    if (!requests.length) toast.dismiss(NOTICE);
    // Further down the page, or behind a dialog, nobody would see it.
    else if (
      newest.length &&
      ((place.current?.getBoundingClientRect().top ?? 0) < 0 ||
        document.querySelector('[role="dialog"]'))
    )
      toast.notice(t("apps.request.above", { app: newest[0].name }), NOTICE);
    // What is new is told by the ids; the rest is new at every drawing.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ids]);
  // Also when one goes: the next takes its place, under the finger.
  const [settled, setSettled] = useState("");
  useEffect(() => {
    const timer = setTimeout(() => setSettled(ids), SETTLED_MS);
    return () => clearTimeout(timer);
  }, [ids]);
  const waits = busy || settled !== ids;

  const answer = async (request: AppRequest, allow: boolean) => {
    if (waits) return;
    setBusy(true);
    try {
      const now = await api.answerApp(request.id, allow);
      queryClient.setQueryData<AppsAnswer>(APPS_KEY, now);
      toast.success(
        t(allow ? "apps.request.allowed" : "apps.request.refused", {
          app: request.name,
        }),
      );
      // The button that was pressed goes with the question.
      moveOn(now.requests.filter(({ allowed }) => !allowed).length);
    } catch (failure) {
      if (!saidByThePage(failure))
        toast.error(errorText(failure, t, lang), helpForError(failure));
      // It may no longer be asked.
      queryClient.invalidateQueries({ queryKey: APPS_KEY });
    } finally {
      setBusy(false);
    }
  };

  return (
    // There before it has anything to say, so that it is read out.
    <div
      ref={place}
      role="status"
      tabIndex={-1}
      className="container grid gap-3 pb-3 pt-4 empty:absolute empty:p-0 focus:outline-none lg:pb-0"
      {...focus.area}
    >
      {requests.map((request) => {
        // The name comes from the application: what is in it, writing from
        // right to left included, stays within it.
        const [before, after] = t("apps.request", {
          app: NAME,
          address: request.from,
        }).split(NAME);
        return (
          <section
            key={request.id}
            aria-labelledby={`app-${request.id}`}
            className="card card-lit grid gap-3 border-2 border-signal-ink p-4.5"
          >
            <h2
              id={`app-${request.id}`}
              className="flex items-start gap-3 text-xl font-semibold leading-snug [overflow-wrap:anywhere]"
            >
              <Smartphone
                className="mt-0.5 h-6 w-6 shrink-0 text-signal-ink"
                aria-hidden
              />
              <span>
                {before}
                <bdi>{request.name}</bdi>
                {after}
              </span>
            </h2>
            <p className="text-base leading-relaxed">
              {t("apps.request.text")}
            </p>
            <div className="flex flex-wrap gap-2">
              <Button
                variant="secondary"
                aria-disabled={waits}
                onClick={() => answer(request, false)}
              >
                {t("apps.request.refuse")}
              </Button>
              <Button
                aria-disabled={waits}
                onClick={() => answer(request, true)}
              >
                {t("apps.request.allow")}
              </Button>
            </div>
          </section>
        );
      })}
    </div>
  );
}
