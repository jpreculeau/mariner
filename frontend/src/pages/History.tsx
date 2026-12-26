import { useEffect, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Loader2, TriangleAlert } from "lucide-react";
import { OutcomeIcon, PrintFigures } from "@/components/PrintFigures";
import { TimelapseVideo } from "@/components/TimelapseVideo";
import { layersOf } from "@/lib/prints";
import { Button } from "@/components/ui/button";
import { focusContent, useFocusWithin } from "@/hooks/use-focus-within";
import { usePageTitle } from "@/hooks/use-page-title";
import { api, type PrintHistory } from "@/lib/api";
import { errorText, saidByThePage } from "@/lib/errors";
import { useI18n } from "@/lib/i18n";

const OUTCOMES = ["completed", "stopped", "unknown"] as const;

function Totals({ history }: { history: PrintHistory }) {
  const { t } = useI18n();
  const { totals, prints } = history;
  const uncounted = prints.filter(
    (print) => print.resin_volume_ml === null && print.resin_weight_g === null,
  ).length;
  return (
    <section
      aria-labelledby="history-totals"
      className="mb-6 rounded-lg border bg-card p-6"
    >
      <h2 id="history-totals" className="text-base font-semibold">
        {t("history.totals")}
      </h2>
      <p className="mt-1 text-sm text-muted-foreground">
        {OUTCOMES.filter((outcome) => totals[outcome] > 0)
          .map((outcome) =>
            t(`history.count.${outcome}`, { count: totals[outcome] }),
          )
          .join(" · ")}
      </p>
      <PrintFigures figures={totals} />
      {uncounted > 0 && (
        <p className="mt-3 text-sm text-muted-foreground">
          {t(
            uncounted === 1
              ? "history.unknownResin.one"
              : "history.unknownResin.many",
            { count: uncounted },
          )}
        </p>
      )}
    </section>
  );
}

function Prints({ history }: { history: PrintHistory }) {
  const { t, moment } = useI18n();
  return (
    <section>
      <h2 id="history-prints" className="sr-only">
        {t("history.prints")}
      </h2>
      <ul
        aria-labelledby="history-prints"
        className="divide-y rounded-lg border bg-card"
      >
        {history.prints.map((print) => (
          <li
            key={`${print.begin_time} ${print.end_time} ${print.filename}`}
            className="px-4 py-3"
          >
            <p className="break-all font-mono text-sm font-medium">
              {print.filename}
            </p>
            <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
              <OutcomeIcon outcome={print.outcome} />
              <span>{t(`lastPrint.${print.outcome}`)}</span>
              <span className="text-muted-foreground">
                {moment(print.begin_time)}
              </span>
            </div>
            <PrintFigures figures={print} layers={layersOf(print)} compact />
            <TimelapseVideo print={print} />
          </li>
        ))}
      </ul>
    </section>
  );
}

/** A panel that stands in place of the list. */
function Panel({ title, text }: { title: string; text: string }) {
  return (
    <div className="rounded-lg border bg-card px-6 py-12 text-center">
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="mx-auto mt-1 max-w-prose text-base leading-relaxed text-muted-foreground">
        {text}
      </p>
    </div>
  );
}

/** The prints that ended, as Mariner saw them: nothing here is filled in. */
export default function History() {
  const { t, lang } = useI18n();
  usePageTitle(t("title.history"));
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["history"],
    queryFn: () => api.printHistory(),
    // A print may end while the page is open. Not while nothing could be
    // read: the button to try again would go from under the reader.
    refetchInterval: (query) => (query.state.data ? 60_000 : false),
  });

  // The button to try again goes with the error, and focus with it.
  const focus = useFocusWithin();
  useEffect(() => {
    if (focus.lost()) {
      focusContent();
      focus.forget();
    }
    // `focus` is new at every drawing; what it notes is not.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, error, isLoading]);

  let shown: ReactNode;
  if (isLoading) {
    shown = (
      <div role="status" className="flex items-center justify-center py-16">
        <Loader2 className="h-6 w-6 animate-spin text-primary" aria-hidden />
        <span className="ml-2 text-sm text-muted-foreground">
          {t("history.loading")}
        </span>
      </div>
    );
  } else if (saidByThePage(error)) {
    // The screen that is about to replace this page says it.
    shown = null;
  } else if (!data) {
    // Once read, the list stays when asking again fails: it is still true.
    shown = (
      <div
        role="alert"
        className="flex flex-col items-center rounded-lg border bg-card px-6 py-12 text-center"
      >
        <TriangleAlert className="h-8 w-8 text-danger" aria-hidden />
        <h2 className="mt-3 text-lg font-semibold">
          {t("history.error.title")}
        </h2>
        <p className="mt-1 max-w-prose text-sm text-muted-foreground">
          {errorText(error, t, lang)}
        </p>
        <Button variant="outline" className="mt-4" onClick={() => refetch()}>
          {t("history.error.retry")}
        </Button>
      </div>
    );
  } else if (data.kept_at_most === 0) {
    shown = (
      <Panel title={t("history.off.title")} text={t("history.off.text")} />
    );
  } else if (data.prints.length === 0) {
    shown = (
      <Panel title={t("history.empty.title")} text={t("history.empty.text")} />
    );
  } else {
    shown = (
      <>
        <Totals history={data} />
        <Prints history={data} />
      </>
    );
  }

  return (
    <div className="container py-6" {...focus.area}>
      <div className="mb-6">
        <h1 className="text-2xl font-bold">{t("history.heading")}</h1>
        {data && data.kept_at_most > 0 && (
          <p className="text-sm text-muted-foreground">
            {t("history.kept", { count: data.kept_at_most })}
          </p>
        )}
      </div>
      {shown}
    </div>
  );
}
