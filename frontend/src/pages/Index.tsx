import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { PrintViews } from "@/components/PrintViews";
import { PrintProgress } from "@/components/PrintProgress";
import { AdhesionNotice } from "@/components/AdhesionNotice";
import { OnlyWatched } from "@/components/OnlyWatched";
import { PrintControls } from "@/components/PrintControls";
import { CameraPictures } from "@/components/CameraPictures";
import { Equipment } from "@/components/Equipment";
import { UpkeepDue } from "@/components/Upkeep";
import { PrintWaiting } from "@/components/PrintWaiting";
import { PrintAgain } from "@/components/PrintAgain";
import { LastPrintCard } from "@/components/LastPrintCard";
import { FileDetailDialog } from "@/components/FileDetailDialog";
import { StartDialog } from "@/components/StartDialog";
import { ReceivedFile } from "@/components/ReceivedFile";
import { WhichPrinter } from "@/components/WhichPrinter";
import {
  api,
  mapPrinterState,
  type FileEntry,
  type PrinterStatus,
} from "@/lib/api";
import { errorText, saidByThePage } from "@/lib/errors";
import { useI18n, type TextKey } from "@/lib/i18n";
import { RECEIVED_FILE } from "@/lib/prints";
import { usePrintStatus } from "@/hooks/use-print-status";
import { useWaiting } from "@/hooks/use-waiting";
import { usePageTitle } from "@/hooks/use-page-title";
import { focusContent, useFocusWithin } from "@/hooks/use-focus-within";
import { toast } from "@/components/ui/sonner";
import { WifiOff, Loader2, Unplug } from "lucide-react";
import { Link } from "react-router";
import { Button } from "@/components/ui/button";

// For how long the last print is what the dashboard shows first.
const JUST_ENDED_SECS = 12 * 3600;

type PrintCommand = "pause_print" | "resume_print" | "cancel_print";

export default function Index() {
  const queryClient = useQueryClient();
  const { t, lang } = useI18n();
  usePageTitle(t("title.dashboard"));
  // The words of the moment, for an answer that comes seconds later.
  const words = useRef({ t, lang });
  words.current = { t, lang };

  const { data, isLoading, error } = usePrintStatus(5000);

  const status: PrinterStatus = data ? mapPrinterState(data.state) : "offline";
  // Mariner itself did not answer.
  const unanswered = Boolean(error || !data);

  // The last finished print, shown only when nothing is printing now.
  // Asked again and again: Mariner writes a print down some seconds after
  // the printer is seen ready, so the first answer may miss it.
  const { data: lastPrint } = useQuery({
    queryKey: ["lastPrint"],
    queryFn: () => api.lastPrint(),
    refetchInterval: 5000,
    enabled: status === "idle",
  });

  // The file a slicer has just sent, for one.
  const { data: received } = useQuery({
    queryKey: RECEIVED_FILE,
    queryFn: () => api.receivedFile(),
    refetchInterval: 5000,
    enabled: status === "idle",
  });

  // What was received before a print may be what it prints: asked anew after.
  const printing = status === "printing" || status === "paused";
  useEffect(() => {
    if (printing) queryClient.resetQueries({ queryKey: RECEIVED_FILE });
  }, [printing, queryClient]);

  // Asked about here, for what is being read to stay when the printer does
  // not answer for a moment.
  const [toPrint, setToPrint] = useState<FileEntry | null>(null);
  const [toRead, setToRead] = useState<FileEntry | null>(null);

  // "Ready to print" is not to be said of a printer about to start.
  const { data: waits } = useWaiting();

  // The buttons of a print go when it is over, and the question of the
  // printer when one begins; with them, what may have focus.
  const focus = useFocusWithin();
  useEffect(() => {
    if (focus.lost()) {
      focusContent();
      // Once: what was lost is not lost again at the next change.
      focus.forget();
    }
    // `focus` is new at every drawing; what it notes is not.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status, isLoading, unanswered, received]);

  // Send a command to the printer and say how it went: a command the
  // printer did not take must not look like one that it did.
  const send = async (command: PrintCommand, done: TextKey) => {
    try {
      await api.printerCommand(command);
      toast.success(words.current.t(done));
    } catch (failure) {
      if (!saidByThePage(failure)) {
        toast.error(errorText(failure, words.current.t, words.current.lang));
      }
      throw failure;
    } finally {
      queryClient.invalidateQueries({ queryKey: ["printStatus"] });
    }
  };

  // The bar above has the name of the printer and what it does.
  const header = <h1 className="sr-only">{t("title.dashboard")}</h1>;

  if (isLoading) {
    return (
      <div className="container py-6">
        {header}
        <div
          role="status"
          className="flex flex-col items-center justify-center rounded-lg border bg-card px-6 py-16"
        >
          <Loader2 className="h-8 w-8 animate-spin text-primary" aria-hidden />
          <p className="mt-4 text-sm text-muted-foreground">
            {t("dashboard.connecting")}
          </p>
        </div>
      </div>
    );
  }

  if (saidByThePage(error)) {
    // The screen that is about to replace this page says it.
    return <div className="container py-6">{header}</div>;
  }

  if (error || !data) {
    // Mariner itself did not answer: not the same as a printer that does
    // not, and not the same thing to check.
    return (
      <div className="container py-6">
        {header}
        <div
          role="alert"
          className="flex flex-col items-center justify-center rounded-lg border border-danger/30 bg-destructive/5 px-6 py-16"
        >
          <WifiOff className="h-8 w-8 text-danger" aria-hidden />
          <h2 className="mt-4 text-lg font-semibold">
            {t("dashboard.unreachable.title")}
          </h2>
          <p className="mt-1 max-w-prose text-center text-base leading-relaxed text-muted-foreground">
            {t("dashboard.unreachable.text")}
          </p>
        </div>
      </div>
    );
  }

  const job = {
    fileName: data.selected_file || "",
    currentLayer: data.current_layer ?? 0,
    totalLayers: data.layer_count ?? 0,
    progress: data.progress,
    progressUnknown: data.progress_unknown,
    elapsedTime: data.print_time_secs
      ? data.print_time_secs - (data.time_left_secs ?? 0)
      : 0,
    remainingTime: data.time_left_secs ?? 0,
    status,
    endsAt: data.ends_at ?? null,
    timeLeftSource: data.time_left_source,
  };

  const idle = status === "idle" && !waits?.waiting && !waits?.sending;
  // Nothing is printed from here on a printer that is only watched.
  const atRest = idle && !data.only_watched;
  const file = atRest ? received?.file : null;
  const ended = idle ? lastPrint : null;
  const justEnded =
    !!ended && Date.now() / 1000 - ended.end_time < JUST_ENDED_SECS;
  // What came last is first: the file, or the end of a print.
  const fileFirst =
    !!file && (!justEnded || (file.last_modified ?? 0) > ended.end_time);
  const receivedCard = file && (
    <ReceivedFile file={file} onPrint={setToPrint} onDetails={setToRead} />
  );

  return (
    <div className="container py-6" {...focus.area}>
      {header}
      {toPrint && (
        <StartDialog file={toPrint} onClose={() => setToPrint(null)} />
      )}
      {toRead && (
        <FileDetailDialog
          file={toRead}
          open
          onOpenChange={() => setToRead(null)}
        />
      )}

      {printing ? (
        <div className="grid items-start gap-5 lg:grid-cols-2">
          <div className="rounded-lg border bg-card p-5">
            <PrintProgress job={job} />
            <AdhesionNotice check={data.adhesion_check} />
          </div>
          {data.only_watched ? (
            <OnlyWatched />
          ) : (
            <PrintControls
              status={status}
              fileName={job.fileName}
              progress={job.progressUnknown ? null : job.progress}
              onPause={() => send("pause_print", "print.paused")}
              onResume={() => send("resume_print", "print.resumed")}
              onCancel={() => send("cancel_print", "print.cancelled")}
            />
          )}
          <div className="lg:col-start-2 lg:row-span-3 lg:row-start-1">
            <PrintViews
              fileName={job.fileName}
              layer={job.currentLayer}
              layers={job.totalLayers}
            />
          </div>
          <div className="grid gap-5">
            <Equipment folded />
            <UpkeepDue />
          </div>
        </div>
      ) : (
        <div className="grid items-start gap-5 lg:grid-cols-[3fr_2fr]">
          <div className="flex min-w-0 flex-col gap-5">
            <WhichPrinter />
            {data.only_watched && <OnlyWatched />}
            <PrintWaiting />

            {fileFirst && receivedCard}
            {justEnded && (
              <LastPrintCard
                print={ended}
                onAgain={data.only_watched ? undefined : setToPrint}
              />
            )}
            {!fileFirst && receivedCard}

            {atRest && !file && !justEnded && (
              <div className="grid justify-items-start gap-4 rounded-lg border bg-card p-5">
                <div>
                  <h2 className="text-xl font-bold">
                    {t("dashboard.idle.title")}
                  </h2>
                  <p className="mt-1 max-w-prose text-base leading-relaxed text-muted-foreground">
                    {t("dashboard.idle.text")}
                  </p>
                </div>
                <Button asChild variant="outline" size="lg" className="w-full">
                  <Link to="/files">{t("dashboard.idle.open")}</Link>
                </Button>
              </div>
            )}
            {atRest && (file || justEnded) && (
              <Button asChild variant="link" className="self-start px-0">
                <Link to="/files">{t("dashboard.other")}</Link>
              </Button>
            )}

            {status === "offline" && (
              <div className="grid justify-items-start gap-3 rounded-lg border border-danger/30 bg-destructive/5 p-5">
                <h2 className="flex items-center gap-2 text-xl font-bold">
                  <Unplug
                    className="h-5 w-5 shrink-0 text-danger"
                    aria-hidden
                  />
                  {t("dashboard.offline.title")}
                </h2>
                <p className="max-w-prose text-base leading-relaxed text-muted-foreground">
                  {t("dashboard.offline.text")}
                </p>
                <Button asChild variant="outline">
                  <Link to="/settings#diagnostics">
                    {t("dashboard.offline.diagnostics")}
                  </Link>
                </Button>
              </div>
            )}
          </div>

          <div className="grid min-w-0 gap-5 empty:hidden">
            <Equipment />
            <UpkeepDue />
            <CameraPictures />
          </div>

          <div className="grid min-w-0 gap-5 empty:hidden lg:col-start-1">
            {ended && !justEnded && <LastPrintCard print={ended} />}
            <PrintAgain
              atRest={status === "idle" && !data.only_watched}
              lastEnd={lastPrint?.end_time}
            />
          </div>
        </div>
      )}
    </div>
  );
}
