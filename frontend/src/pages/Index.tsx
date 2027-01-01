import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { PrintViews } from "@/components/PrintViews";
import { PrintProgress } from "@/components/PrintProgress";
import {
  AdhesionExplained,
  AdhesionNotice,
  AdhesionQuestion,
} from "@/components/AdhesionNotice";
import { OnlyWatched } from "@/components/OnlyWatched";
import { PrintControls } from "@/components/PrintControls";
import { CameraPictures } from "@/components/CameraPictures";
import { Equipment } from "@/components/Equipment";
import { UpkeepDue } from "@/components/Upkeep";
import { PrintWaiting } from "@/components/PrintWaiting";
import { PlateDialog, PlateMoves } from "@/components/Plate";
import { RobotAtWork, RobotButtons, RobotDialog } from "@/components/Robots";
import { PrintAgain } from "@/components/PrintAgain";
import { LastPrintCard } from "@/components/LastPrintCard";
import { FileDetailDialog } from "@/components/FileDetailDialog";
import { StillMoving } from "@/components/StillMoving";
import { GrowthNotice } from "@/components/GrowthNotice";
import { SupplyNotice } from "@/components/SupplyNotice";
import { StartDialog } from "@/components/StartDialog";
import { ReceivedFile } from "@/components/ReceivedFile";
import { WhatToDo } from "@/components/WhatToDo";
import { WhichPrinter } from "@/components/WhichPrinter";
import {
  api,
  mapPrinterState,
  type LastSeen,
  type FileEntry,
  type PlateWork,
  type RobotName,
  type PrinterStatus,
} from "@/lib/api";
import { helpForError } from "@/lib/help";
import { errorText, saidByThePage } from "@/lib/errors";
import { useI18n, type TextKey } from "@/lib/i18n";
import { hasJustEnded, isToBeSeen, RECEIVED_FILE } from "@/lib/prints";
import { usePlate } from "@/hooks/use-plate";
import { useRobots } from "@/hooks/use-robots";
import { usePrintStatus } from "@/hooks/use-print-status";
import { useWaiting } from "@/hooks/use-waiting";
import { usePageTitle } from "@/hooks/use-page-title";
import { focusContent, useFocusWithin } from "@/hooks/use-focus-within";
import { toast } from "@/components/ui/sonner";
import { WifiOff, Loader2, Unplug } from "lucide-react";
import { Link } from "react-router";
import { Button } from "@/components/ui/button";

/** What the guide says of a printer that does not answer. */
const SILENT = "first-visit-and-first-print.help-printer-answers";

type PrintCommand = "pause_print" | "resume_print" | "cancel_print";

const isUnderWay = (state: string) =>
  ["printing", "paused"].includes(mapPrinterState(state));

/** How far a print was when it, or Meepearl, was last heard of. */
function LostSight({
  seen,
  unreachable,
}: {
  seen: LastSeen;
  /** It is Meepearl that does not answer, and not the printer. */
  unreachable: boolean;
}) {
  const { t, clock } = useI18n();
  return (
    <section className="grid gap-5 card p-4.5" aria-labelledby="lost-sight">
      <div className="flex gap-3 rounded-md border p-4">
        <WifiOff className="mt-1 h-5 w-5 shrink-0 text-warning" aria-hidden />
        <div className="min-w-0">
          <div role="status">
            <h2 id="lost-sight" className="text-lg font-semibold">
              {t("dashboard.lost.title", { time: clock(seen.seen_at) })}
            </h2>
            <p className="mt-1 leading-relaxed">
              {t(
                mapPrinterState(seen.state) === "paused"
                  ? "dashboard.lost.paused"
                  : "dashboard.lost.text",
              )}{" "}
              {t(
                unreachable
                  ? "dashboard.unreachable.text"
                  : "dashboard.lost.why",
              )}{" "}
              <WhatToDo at={unreachable ? "errors.error-network" : SILENT} />
            </p>
          </div>
          {/* Not read aloud again each time the minute of it changes. */}
          {!unreachable && mapPrinterState(seen.state) === "printing" && (
            <StillMoving />
          )}
        </div>
      </div>
      <PrintProgress
        job={{
          fileName: seen.selected_file,
          currentLayer: seen.current_layer ?? 0,
          totalLayers: seen.layer_count ?? 0,
          progress: seen.progress,
          progressUnknown: seen.progress_unknown,
          // Neither moves on with what is no longer heard.
          elapsedTime: 0,
          remainingTime: 0,
          status: mapPrinterState(seen.state),
          endsAt: seen.ends_at ?? null,
          timeLeftSource: seen.time_left_source,
        }}
      />
    </section>
  );
}

export default function Index() {
  const queryClient = useQueryClient();
  const { t, lang } = useI18n();
  usePageTitle(t("title.dashboard"));
  // The words of the moment, for an answer that comes seconds later.
  const words = useRef({ t, lang });
  words.current = { t, lang };

  const { data, dataUpdatedAt, isLoading, error } = usePrintStatus(5000);

  const status: PrinterStatus = data ? mapPrinterState(data.state) : "offline";
  // Meepearl itself did not answer.
  const unanswered = Boolean(error || !data);

  // The last finished print, shown only when nothing is printing now.
  // Asked again and again: Meepearl writes a print down some seconds after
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

  // Nor of one whose plate moves.
  const plate = usePlate(!!data && !data.only_watched);
  const robots = useRobots();
  const isBusy = !!plate?.moving || !!robots?.working;
  const [toAsk, setToAsk] = useState<RobotName | null>(null);
  const [toMove, setToMove] = useState<PlateWork | null>(null);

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
  }, [
    status,
    isLoading,
    unanswered,
    received,
    plate?.moving?.id,
    robots?.working?.id,
    data?.supply?.id,
    data?.not_growing?.id,
  ]);

  // Send a command to the printer and say how it went: a command the
  // printer did not take must not look like one that it did.
  const send = async (command: PrintCommand, done: TextKey) => {
    try {
      await api.printerCommand(command);
      toast.success(words.current.t(done));
    } catch (failure) {
      if (!saidByThePage(failure)) {
        toast.error(
          errorText(failure, words.current.t, words.current.lang),
          helpForError(failure),
        );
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
      <div className="container pb-6 pt-1 lg:pt-6">
        {header}
        <div
          role="status"
          className="flex flex-col items-center justify-center card px-6 py-16"
        >
          <Loader2
            className="h-8 w-8 animate-spin text-signal-ink"
            aria-hidden
          />
          <p className="mt-4 text-sm text-muted-foreground">
            {t("dashboard.connecting")}
          </p>
        </div>
      </div>
    );
  }

  if (saidByThePage(error)) {
    // The screen that is about to replace this page says it.
    return <div className="container pb-6 pt-1 lg:pt-6">{header}</div>;
  }

  // The print as it was last heard of: it most likely goes on, and what is
  // known of it is worth more than an empty page.
  const lastSeen: LastSeen | undefined = !error
    ? data?.last_seen
    : data && isUnderWay(data.state)
      ? { ...data, seen_at: Math.floor(dataUpdatedAt / 1000) }
      : data?.last_seen;
  const lost = lastSeen && (
    <LostSight seen={lastSeen} unreachable={Boolean(error)} />
  );

  if (error && lost) {
    return (
      <div className="container pb-6 pt-1 lg:pt-6">
        {header}
        {lost}
      </div>
    );
  }

  if (error || !data) {
    // Meepearl itself did not answer: not the same as a printer that does
    // not, and not the same thing to check.
    return (
      <div className="container pb-6 pt-1 lg:pt-6">
        {header}
        <div
          role="alert"
          className="flex flex-col items-center justify-center rounded-lg border border-danger/30 bg-destructive/5 px-6 py-16"
        >
          <WifiOff className="h-8 w-8 text-danger" aria-hidden />
          <h2 className="mt-4 text-xl">{t("dashboard.unreachable.title")}</h2>
          <p className="mt-1 max-w-prose text-center text-base leading-relaxed text-muted-foreground">
            {t("dashboard.unreachable.text")}{" "}
            <WhatToDo at="errors.error-network" />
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
      ? (data.expected_secs ?? data.print_time_secs) -
        (data.time_left_secs ?? 0)
      : 0,
    remainingTime: data.time_left_secs ?? 0,
    status,
    endsAt: data.ends_at ?? null,
    timeLeftSource: data.time_left_source,
  };

  // The print waits for somebody to go and see whether it holds.
  const asked = status === "paused" && isToBeSeen(data.adhesion_check);
  const idle = status === "idle" && !waits?.waiting && !waits?.sending;
  // Nothing is printed from here on a printer that is only watched.
  const atRest = idle && !data.only_watched && !isBusy;
  const file = atRest ? received?.file : null;
  const ended = idle && !isBusy ? lastPrint : null;
  const justEnded = !!ended && hasJustEnded(ended);
  // What came last is first: the file, or the end of a print.
  const fileFirst =
    !!file && (!justEnded || (file.last_modified ?? 0) > ended.end_time);
  const receivedCard = file && (
    <ReceivedFile file={file} onPrint={setToPrint} onDetails={setToRead} />
  );

  return (
    <div className="container pb-6 pt-1 lg:pt-6" {...focus.area}>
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

      {toMove && (
        <PlateDialog
          what={toMove}
          canHeat={plate?.can_heat ?? false}
          stirsDownTo={plate?.stirs_down_to}
          onClose={() => setToMove(null)}
        />
      )}
      {toAsk && <RobotDialog robot={toAsk} onClose={() => setToAsk(null)} />}

      {/* Whatever the printer says meanwhile: this is what stops its plate. */}
      {plate && <PlateMoves look={plate} />}
      {robots && <RobotAtWork look={robots} />}

      {printing ? (
        <div className="grid items-start gap-5 lg:grid-cols-[2fr_3fr]">
          <div className="grid gap-5">
            <AdhesionQuestion check={data.adhesion_check} />
            {asked ? null : (
              <div className="card card-lit p-4.5">
                <PrintProgress job={job} />
                <AdhesionNotice check={data.adhesion_check} />
              </div>
            )}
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
            {asked && <AdhesionExplained fileName={job.fileName} />}
            <GrowthNotice stopped={data.not_growing} underWay />
            <SupplyNotice weakened={data.supply} underWay />
          </div>
          <div className="flex min-w-0 flex-col gap-5">
            {/* Under the pictures where they are side by side with the rest. */}
            <div className="grid gap-5 empty:hidden lg:order-last">
              <Equipment folded />
              <UpkeepDue />
            </div>
            <PrintViews fileName={job.fileName} layer={job.currentLayer} />
          </div>
        </div>
      ) : (
        <div className="grid items-start gap-5 lg:grid-cols-[3fr_2fr] lg:grid-rows-[auto_1fr]">
          <div className="flex min-w-0 flex-col gap-5">
            <WhichPrinter />
            {data.only_watched && <OnlyWatched />}
            <PrintWaiting />
            <GrowthNotice stopped={data.not_growing} underWay={!!lastSeen} />
            <SupplyNotice weakened={data.supply} underWay={!!lastSeen} />

            {fileFirst && receivedCard}
            {justEnded && (
              <LastPrintCard
                print={ended}
                onAgain={data.only_watched ? undefined : setToPrint}
                onDrip={plate ? () => setToMove("drip") : undefined}
              />
            )}
            {!fileFirst && receivedCard}

            {atRest && !file && !justEnded && (
              <div className="grid justify-items-start gap-4 card p-4.5">
                <div>
                  <h2 className="text-2xl">{t("dashboard.idle.title")}</h2>
                  <p className="mt-1 max-w-prose text-base leading-relaxed text-muted-foreground">
                    {t("dashboard.idle.text")}
                  </p>
                </div>
                <Button
                  asChild
                  variant="secondary"
                  size="lg"
                  className="w-full"
                >
                  <Link to="/files">{t("dashboard.idle.open")}</Link>
                </Button>
              </div>
            )}
            {atRest && (file || justEnded) && (
              <Button asChild variant="secondary" size="lg">
                <Link to="/files">{t("dashboard.other")}</Link>
              </Button>
            )}
            {atRest && plate && (
              <Button
                variant="secondary"
                size="lg"
                onClick={() => setToMove("stir")}
              >
                {t("plate.stir")}
              </Button>
            )}

            {idle && !isBusy && robots && (
              <RobotButtons look={robots} onAsk={setToAsk} />
            )}

            {lost}
            {status === "offline" && !lost && !plate?.moving && (
              <div className="grid justify-items-start gap-3 rounded-lg border border-danger/30 bg-destructive/5 p-4.5">
                <h2 className="flex items-center gap-2 text-2xl">
                  <Unplug
                    className="h-5 w-5 shrink-0 text-danger"
                    aria-hidden
                  />
                  {t("dashboard.offline.title")}
                </h2>
                <p className="max-w-prose text-base leading-relaxed text-muted-foreground">
                  {t("dashboard.offline.text")} <WhatToDo at={SILENT} />
                </p>
                <Button asChild variant="secondary">
                  <Link to="/settings/computer#diagnostics">
                    {t("dashboard.offline.diagnostics")}
                  </Link>
                </Button>
              </div>
            )}
          </div>

          <div className="grid min-w-0 gap-5 empty:hidden lg:row-span-2">
            <Equipment />
            <UpkeepDue />
            <CameraPictures />
          </div>

          <div className="grid min-w-0 gap-5 empty:hidden lg:col-start-1">
            {ended && !justEnded && <LastPrintCard print={ended} />}
            <PrintAgain atRest={atRest} lastEnd={lastPrint?.end_time} />
          </div>
        </div>
      )}
    </div>
  );
}
