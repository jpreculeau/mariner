import {
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  Flag,
  HelpCircle,
  Loader2,
  Thermometer,
  type LucideIcon,
} from "lucide-react";
import { FileWarnings } from "@/components/FileWarnings";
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
import { FilmNotice } from "@/components/Upkeep";
import { VatResin } from "@/components/Resins";
import { MinutesOption } from "@/components/MinutesOption";
import { FinishAt } from "@/components/FinishAt";
import { usePrintStatus } from "@/hooks/use-print-status";
import { useStartPrint } from "@/hooks/use-start-print";
import { useGoneThrough } from "@/hooks/use-gone-through";
import { useWaiting } from "@/hooks/use-waiting";
import { useFromInternet } from "@/lib/access";
import {
  api,
  ApiError,
  mapPrinterState,
  type FileDetailsResponse,
  type FileEntry,
  type WarmthQuestion,
} from "@/lib/api";
import { ErrorLine } from "@/components/WhatToDo";
import { helpForError } from "@/lib/help";
import { errorText, saidByThePage } from "@/lib/errors";
import { finishAt, keepFinish } from "@/lib/finish";
import { useI18n, type Translate } from "@/lib/i18n";
import { fullName } from "@/lib/printerModels";
import { lastMinutes, STIR_BESIDES_SECS } from "@/lib/plate";
import { resinOf } from "@/lib/prints";

function Line({
  icon: Icon,
  children,
}: {
  icon: LucideIcon;
  children: ReactNode;
}) {
  return (
    <li className="flex gap-3">
      <Icon className="mt-1 h-4 w-4 shrink-0 text-signal-ink" aria-hidden />
      <span className="min-w-0">{children}</span>
    </li>
  );
}

/** The second of two quick presses is not for what came in between. */
const READ_WITHIN_MS = 700;

/** What Meepearl knows before the print: only what was looked at is ticked. */
function Known({
  details,
  asked,
  planned,
  stirred,
}: {
  details: FileDetailsResponse;
  /** It is not to start now. */
  planned: boolean;
  /** For how many minutes the resin is stirred first. */
  stirred: number;
  /** The temperature is asked about: said there. */
  asked: boolean;
}) {
  const { t, lang, number, clock } = useI18n();
  const { data: kept } = useQuery({
    queryKey: ["settings"],
    queryFn: () => api.settings(),
  });
  const { data: around } = useQuery({
    queryKey: ["equipment"],
    queryFn: () => api.equipment(),
  });
  const printer = kept?.settings.printer_profile;
  const resin = resinOf(details, lang);
  const holds = printer?.vat_ml != null && details.resin_volume_ml !== null;
  const warmth = around?.temperature;
  return (
    <>
      <FilmNotice layers={details.layer_count} />
      <ul className="grid gap-2">
        {details.fits && details.too_tall_mm === null && printer && (
          <Line icon={Check}>
            {t("start.fits", { printer: fullName(printer) })}
          </Line>
        )}
        {resin && details.vat_ml === null && (
          <Line icon={Check}>
            {t(holds ? "start.vatHolds" : "start.resin", { resin })}
          </Line>
        )}
        {warmth && !asked && (
          <Line icon={Thermometer}>
            {`${number(warmth.degrees, 1)}\u00a0${warmth.unit}`}
          </Line>
        )}
        {details.print_time_secs > 0 && !planned && (
          <Line icon={Flag}>
            {t("start.endsAt", {
              time: clock(
                Math.round(Date.now() / 1000) +
                  (details.expected_secs ?? details.print_time_secs) +
                  (stirred > 0 ? stirSecs(stirred) : 0),
              ),
            })}
          </Line>
        )}
      </ul>
    </>
  );
}

/** It is not the temperature that was set for printing. */
function Warmth({
  question,
  mayWait,
}: {
  question: WarmthQuestion;
  mayWait: boolean;
}) {
  const { t, number } = useI18n();
  const said = question.temperature;
  return (
    <div className="flex gap-3">
      <Thermometer className="mt-1 h-4 w-4 shrink-0 text-warning" aria-hidden />
      <p className="min-w-0 leading-relaxed">
        <strong className="font-semibold">
          {said
            ? t("warmth.title", {
                degrees: `${number(said.degrees, 1)}\u00a0${said.unit}`,
              })
            : t("warmth.unknown")}
        </strong>
        {". "}
        {t(`warmth.${question.code}`, {
          from: number(question.from, 0),
          to: number(question.to, 0),
        })}{" "}
        {mayWait && t(question.heats ? "warmth.heats" : "warmth.waits")}
      </p>
    </div>
  );
}

const stirSecs = (minutes: number) => 60 * minutes + STIR_BESIDES_SECS;

/** For how long the resin has stood, where that is known. */
function stoodFor(secs: number | null | undefined, t: Translate): string {
  if (secs == null) return "";
  const hours = Math.floor(secs / 3600);
  if (hours < 1) return t("stir.stood.short");
  if (hours < 48) return t("stir.stood.hours", { count: hours });
  return t("stir.stood.days", { count: Math.floor(hours / 24) });
}

const nameOf = (path: string) => path.replace(/^.*\//, "");

/** Why no print can be started now, by what the printer does. */
const HINDERS = {
  idle: null,
  printing: "start.printing",
  paused: "start.printing",
  offline: "start.offline",
} as const;

const canWait = (question: WarmthQuestion, fromInternet: boolean) =>
  question.code === "too_cold" && !fromInternet;

/**
 * Asked before any print is started from the page: what Meepearl knows of it,
 * whether to wait where it is too cold, and what it cannot see.
 */
export function StartDialog({
  file,
  onClose,
  onStarted,
}: {
  file: FileEntry;
  /** Told whether the file is no longer there. */
  onClose: (gone?: boolean) => void;
  onStarted?: () => void;
}) {
  const { t, lang } = useI18n();
  const fromInternet = useFromInternet();
  const queryClient = useQueryClient();
  const {
    data,
    error: failure,
    isFetchedAfterMount,
  } = useQuery({
    queryKey: ["fileDetails", file.path],
    queryFn: () => api.fileDetails(file.path),
    refetchOnMount: "always",
  });
  // Not what was read before: another file may have come under this name.
  // A reading that fails leaves the one before in place.
  const details = isFetchedAfterMount && !failure ? data : undefined;
  const error = isFetchedAfterMount ? failure : null;
  useGoneThrough(["fileDetails", file.path], details);
  // What the printer made last is on the plate until somebody takes it off.
  const { data: last } = useQuery({
    queryKey: ["lastPrint"],
    queryFn: () => api.lastPrint(),
  });
  // Known at once where it can be; asked again by the server all the same.
  const {
    data: known,
    fetchStatus,
    error: unasked,
    refetch: askBefore,
  } = useQuery({
    queryKey: ["beforePrint", file.path],
    queryFn: () => api.beforePrint(),
    gcTime: 0,
    staleTime: 0,
    retry: false,
    // It does not change under the eyes of who is reading it.
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  // Put off while the browser says that it is offline, too: not known yet.
  const asksBefore = fetchStatus !== "idle";
  const before = known?.question;
  // Whether to pause this print to see that it holds: as the settings say,
  // until the reader says otherwise for this one.
  const [checkAdhesion, setCheckAdhesion] = useState<boolean | null>(null);
  // For how many minutes the resin is stirred first, 0 if it is not: as the
  // settings say as well, until then.
  const [chosenStir, setChosenStir] = useState<number | null>(null);
  const stir = known?.stir ? (chosenStir ?? known.stir.minutes) : 0;
  const { start, starting, question } = useStartPrint({
    path: file.path,
    onStarted: () => {
      onClose();
      onStarted?.();
      queryClient.invalidateQueries({ queryKey: ["printStatus"] });
    },
    onRefused: (refusal) => {
      if (!saidByThePage(refusal))
        toast.error(errorText(refusal, t, lang), helpForError(refusal));
      // Gone, for one: what offered it is old.
      queryClient.invalidateQueries({ queryKey: ["files"] });
      queryClient.invalidateQueries({ queryKey: ["lastPrint"] });
      if (
        refusal instanceof ApiError &&
        (refusal.code === "file_gone" || refusal.code === "name_is_a_folder")
      ) {
        onClose(true);
      }
    },
  });
  const asked = question ?? before ?? null;
  // Not before what is known of it is there to be read.
  const reading = !(details || error) || asksBefore;
  // Nor without knowing whether the resin is to be stirred first, or whether
  // it is too cold: a print would start where the settings say otherwise.
  const isUnknown = !!unasked;
  // Asked again and again, for the reason to go once it no longer holds.
  const { data: now } = usePrintStatus(5000);
  const { data: waits } = useWaiting();
  const waiting = waits?.waiting?.file;
  const tooCold = asked !== null && canWait(asked, fromInternet);
  // One print waits at a time: the server would refuse a second.
  const mayWait = tooCold && !waiting;
  // Once asked for, the print under way may be this one.
  const hinders = starting
    ? null
    : waits?.sending
      ? "start.printing"
      : waits?.waiting?.stirring
        ? "error.plate_moving"
        : now
          ? HINDERS[mapPrinterState(now.state)]
          : null;
  const plate = useId();
  // When what the buttons now answer was asked: known in advance, or by the
  // server after a press.
  const askedAt = useRef(-Infinity);
  useLayoutEffect(() => {
    if (question ?? before) askedAt.current = Date.now();
  }, [question, before]);
  const [pressed, setPressed] = useState<"wait" | "ignore">();
  // When it is to be over, for it to start later. The choice stands whatever
  // comes in between: only who made it goes back to a print that starts now.
  const [finish, setFinish] = useState<string | null>(null);
  const plans = finish !== null;
  const prints = details?.expected_secs ?? details?.print_time_secs ?? 0;
  const lasts = prints > 0 && stir > 0 ? prints + stirSecs(stir) : prints;
  // One print waits at a time, for its time as for the warmth.
  const mayPlan = lasts > 0 && !fromInternet && !waiting && !hinders;
  const canPrint = !starting && !reading && !isUnknown && hinders === null;
  const print = (warmth?: "wait" | "ignore") => {
    if (!canPrint) return;
    if (Date.now() - askedAt.current < READ_WITHIN_MS) return;
    setPressed(warmth);
    start({
      adhesion: checkAdhesion ?? undefined,
      warmth,
      stir: stir || undefined,
    });
  };
  // Paused until somebody comes, it would not be over in time: only if asked.
  const adhesion =
    checkAdhesion ??
    (plans && details?.adhesion_check ? false : details?.adhesion_check);
  const canPlan =
    mayPlan &&
    known?.later !== undefined &&
    plans &&
    finishAt(finish, lasts, Date.now()) !== null;
  const plan = () => {
    if (starting || reading || !canPlan) return;
    const now = Date.now();
    const end = finishAt(finish, lasts, now);
    if (end === null) return;
    keepFinish(finish);
    // By how long it is, not by a date: the clock of a small computer can be
    // wrong.
    start({
      adhesion: adhesion ?? undefined,
      finishIn: Math.ceil((end - now) / 1000),
      stir: stir || undefined,
    });
  };
  const willWait = starting && pressed === "wait";
  const willPrint = starting && !willWait;
  const spinner = <Loader2 className="h-4 w-4 animate-spin" aria-hidden />;
  return (
    <Dialog open onOpenChange={() => onClose()}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="[overflow-wrap:anywhere]">
            {t("start.title", { file: file.filename })}
          </DialogTitle>
          <DialogDescription
            asChild
            className="grid gap-3 pt-2 text-left text-foreground"
          >
            <div>
              <div role="status" className="font-medium empty:absolute">
                {hinders
                  ? t(hinders)
                  : waiting &&
                    (plans
                      ? t("error.already_waiting")
                      : waiting === file.path
                        ? t("start.waits")
                        : t("start.replaces", { file: nameOf(waiting) }))}
              </div>
              {/* There before it is said, for what is found late to be read out. */}
              <div role="status" className="grid gap-3 empty:absolute">
                {details && <FileWarnings details={details} />}
              </div>
              {details ? (
                <Known
                  details={details}
                  asked={asked !== null}
                  planned={plans}
                  stirred={stir}
                />
              ) : error ? (
                !saidByThePage(error) && (
                  <p role="alert" className="text-danger">
                    <ErrorLine error={error} />
                  </p>
                )
              ) : null}
              {unasked && !asksBefore && !saidByThePage(unasked) && (
                <div role="alert" className="grid justify-items-start gap-3">
                  <p className="text-danger">
                    <ErrorLine error={unasked} />
                  </p>
                  <Button
                    type="button"
                    variant="secondary"
                    onClick={() => askBefore()}
                  >
                    {t("internet.again")}
                  </Button>
                </div>
              )}
              {reading && (
                <p className="flex items-center gap-2 text-muted-foreground">
                  <Loader2
                    className="h-5 w-5 animate-spin text-signal-ink"
                    aria-hidden
                  />
                  {t("start.reading")}
                </p>
              )}
              {/* There before it has anything to say, so that it is read
                  out. */}
              <div role="status" className="empty:absolute">
                {asked && !plans && (
                  <Warmth question={asked} mayWait={mayWait} />
                )}
              </div>
            </div>
          </DialogDescription>
        </DialogHeader>
        {details && <VatResin last={details.prints?.last_resin} />}
        {adhesion != null && (
          <label className="flex items-start gap-3">
            <input
              type="checkbox"
              aria-describedby="check-adhesion-hint"
              checked={adhesion}
              onChange={(event) => setCheckAdhesion(event.target.checked)}
              className="mt-0.5 h-5 w-5 shrink-0 accent-signal-ink ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
            />
            <span className="min-w-0">
              <span className="font-medium">{t("file.adhesion")}</span>
              <span
                id="check-adhesion-hint"
                className="block text-sm text-muted-foreground"
                aria-hidden
              >
                {t("file.adhesion.hint")}
              </span>
            </span>
          </label>
        )}
        {known?.stir && (
          <MinutesOption
            label={t("stir.first")}
            hint={[stoodFor(known.stir.rested_secs, t), t("stir.first.hint")]
              .filter(Boolean)
              .join(" ")}
            minutes={stir}
            atFirst={
              known.stir.minutes ||
              known.stir.setting_minutes ||
              lastMinutes("stir")
            }
            onChange={setChosenStir}
          />
        )}
        {(mayPlan || plans) && (
          <FinishAt
            lasts={lasts}
            time={finish}
            warmth={known && known.later}
            pauses={adhesion === true}
            stirs={stir > 0}
            hindered={!mayPlan || asksBefore}
            onChange={setFinish}
          />
        )}
        <p className="flex gap-3 font-medium">
          <HelpCircle className="mt-1 h-4 w-4 shrink-0" aria-hidden />
          <span id={plate} className="min-w-0 [overflow-wrap:anywhere]">
            {last
              ? t("start.check.after", {
                  file: nameOf(last.filename),
                })
              : t("start.check")}
          </span>
        </p>
        <DialogFooter className="sm:flex-wrap">
          {/* First, for a hasty Enter to start nothing. */}
          <Button
            type="button"
            variant="secondary"
            size="lg"
            autoFocus
            // Read out as the window opens: the one thing asked.
            aria-describedby={plate}
            onClick={() => onClose()}
          >
            {t("start.notYet")}
          </Button>
          {plans ? (
            <Button
              type="button"
              size="lg"
              className="gap-2"
              aria-disabled={starting || reading || !canPlan}
              onClick={plan}
            >
              {starting && spinner}
              {t("finish.plan")}
            </Button>
          ) : (
            <>
              <Button
                type="button"
                size="lg"
                variant={tooCold ? "secondary" : "default"}
                className="gap-2"
                aria-disabled={!canPrint}
                onClick={() => print(asked ? "ignore" : undefined)}
              >
                {willPrint && spinner}
                {t(
                  willPrint
                    ? "file.starting"
                    : asked
                      ? "warmth.now"
                      : details?.misfit
                        ? "file.print.anyway"
                        : "start.yes",
                )}
              </Button>
              {mayWait && (
                <Button
                  type="button"
                  size="lg"
                  className="gap-2"
                  aria-disabled={!canPrint}
                  onClick={() => print("wait")}
                >
                  {willWait && spinner}
                  {t(asked.heats ? "warmth.heat" : "warmth.wait")}
                </Button>
              )}
            </>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
