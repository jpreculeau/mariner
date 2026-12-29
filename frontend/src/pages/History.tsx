import { Fragment, useEffect, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { ChevronDown, Loader2, RotateCw, TriangleAlert } from "lucide-react";
import { ObjectReached } from "@/components/ObjectReached";
import { OutcomeIcon, PrintFigures } from "@/components/PrintFigures";
import { StartDialog } from "@/components/StartDialog";
import { Thumbnail } from "@/components/Thumbnail";
import { TimelapseVideo } from "@/components/TimelapseVideo";
import { layersOf, outcomesOf } from "@/lib/prints";
import { Button } from "@/components/ui/button";
import { focusContent, useFocusWithin } from "@/hooks/use-focus-within";
import { usePrintStatus } from "@/hooks/use-print-status";
import { usePageTitle } from "@/hooks/use-page-title";
import {
  api,
  type FileEntry,
  type LastPrint,
  type PrintHistory,
} from "@/lib/api";
import { ErrorLine } from "@/components/WhatToDo";
import { saidByThePage } from "@/lib/errors";
import { useI18n } from "@/lib/i18n";

function Totals({ history }: { history: PrintHistory }) {
  const { t } = useI18n();
  const { totals, prints } = history;
  const uncounted = prints.filter(
    (print) => print.resin_volume_ml === null && print.resin_weight_g === null,
  ).length;
  return (
    <section aria-labelledby="history-totals" className="mb-8">
      <h2 id="history-totals" className="text-xl">
        {t("history.totals")}
      </h2>
      <p className="mt-1 text-sm text-muted-foreground">
        {outcomesOf(totals, t)}
      </p>
      <PrintFigures figures={totals} as="tiles" />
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

/** What was printed; of one that was stopped, as far as it went. */
function Printed({ print }: { print: LastPrint }) {
  const [missing, setMissing] = useState(false);
  const file = {
    filename: print.filename,
    path: print.filename,
    can_be_printed: true,
    last_modified: print.end_time,
  };
  const size = "h-14 w-14";
  if (print.outcome !== "stopped" || !print.layer_count || missing) {
    return <Thumbnail file={file} className={size} />;
  }
  return (
    <span
      className={`flex ${size} shrink-0 items-center justify-center overflow-hidden rounded-sm bg-muted`}
    >
      <ObjectReached
        url={api.thumbnailUrl(file.path, file.last_modified)}
        done={print.layers_printed / print.layer_count}
        onMissing={() => setMissing(true)}
      />
    </span>
  );
}

/** One print: a line, which opens on the rest and on printing it again. */
function Print({
  print,
  onAgain,
}: {
  print: LastPrint;
  onAgain?: (file: FileEntry) => void;
}) {
  const { t, lang, date, moment, duration, number, money } = useI18n();
  const file: FileEntry = {
    filename: print.filename.replace(/^.*\//, ""),
    path: print.filename,
    can_be_printed: true,
    last_modified: print.end_time,
  };
  const inShort = [
    t(`lastPrint.${print.outcome}`),
    date(print.end_time),
    print.duration_secs !== null && duration(print.duration_secs),
    print.resin_cost !== null &&
      (print.resin_currency
        ? money(print.resin_cost, print.resin_currency)
        : number(print.resin_cost, 2)),
  ].filter(Boolean);
  return (
    <li>
      <details className="group">
        <summary className="flex cursor-pointer list-none items-center gap-4 rounded-lg px-4.5 py-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
          {!print.file_gone && <Printed print={print} />}
          <span className="min-w-0 flex-1">
            <span className="block font-semibold [overflow-wrap:anywhere]">
              {file.filename}
            </span>
            <span className="mt-0.5 flex items-center gap-1.5 text-sm">
              <OutcomeIcon outcome={print.outcome} />
              <span className="min-w-0">
                {inShort.map((said, at) => (
                  // A date or a length of time is not cut in two, as long as
                  // a line holds it.
                  <Fragment key={at}>
                    {at > 0 && " "}
                    <span className="inline-block max-w-full">
                      {said}
                      {at < inShort.length - 1 && " ·"}
                    </span>
                  </Fragment>
                ))}
              </span>
            </span>
          </span>
          <ChevronDown
            className="h-5 w-5 shrink-0 text-muted-foreground group-open:rotate-180"
            aria-hidden
          />
        </summary>
        <div className="grid gap-3 px-4.5 pb-4.5">
          <p className="text-sm text-muted-foreground [overflow-wrap:anywhere]">
            {file.path !== file.filename && (
              <span className="block">{file.path}</span>
            )}
            {t("history.began", { date: moment(print.begin_time) })}
          </p>
          {print.file_gone && (
            <p className="text-sm text-muted-foreground">
              {t("history.fileGone")}
            </p>
          )}
          <PrintFigures figures={print} layers={layersOf(print, lang)} />
          <TimelapseVideo print={print} />
          {onAgain && !print.file_gone && (
            <Button
              variant="secondary"
              className="justify-self-start"
              onClick={() => onAgain(file)}
            >
              <RotateCw aria-hidden />
              {t("lastPrint.again")}
            </Button>
          )}
        </div>
      </details>
    </li>
  );
}

function Prints({ history }: { history: PrintHistory }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [again, setAgain] = useState<FileEntry | null>(null);
  const watched = usePrintStatus(false).data?.only_watched;
  return (
    <section>
      <h2 id="history-prints" className="sr-only">
        {t("history.prints")}
      </h2>
      <ul aria-labelledby="history-prints" className="card divide-y">
        {history.prints.map((print) => (
          <Print
            key={`${print.begin_time} ${print.end_time} ${print.filename}`}
            print={print}
            onAgain={watched ? undefined : setAgain}
          />
        ))}
      </ul>
      {again && (
        <StartDialog
          file={again}
          onClose={() => setAgain(null)}
          onStarted={() => navigate("/")}
        />
      )}
    </section>
  );
}

/** A panel that stands in place of the list. */
function Panel({ title, text }: { title: string; text: string }) {
  return (
    <div className="card px-6 py-12 text-center">
      <h2 className="text-xl">{title}</h2>
      <p className="mx-auto mt-1 max-w-prose text-base leading-relaxed text-muted-foreground">
        {text}
      </p>
    </div>
  );
}

/** The prints that ended, as Meepearl saw them: nothing here is filled in. */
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
        <Loader2 className="h-6 w-6 animate-spin text-signal-ink" aria-hidden />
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
        className="flex flex-col items-center card px-6 py-12 text-center"
      >
        <TriangleAlert className="h-8 w-8 text-danger" aria-hidden />
        <h2 className="mt-3 text-xl">{t("history.error.title")}</h2>
        <p className="mt-1 max-w-prose text-sm text-muted-foreground">
          <ErrorLine error={error} />
        </p>
        <Button variant="secondary" className="mt-4" onClick={() => refetch()}>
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
    <div className="container pb-6 pt-1 lg:pt-6" {...focus.area}>
      <div className="mb-6">
        <h1 className="text-2xl font-semibold">{t("history.heading")}</h1>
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
