import { useEffect, useRef, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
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
import { PrinterOffDialog } from "@/components/PrinterOffDialog";
import { ErrorLine } from "@/components/WhatToDo";
import { api, ApiError, type Tidying } from "@/lib/api";
import { saidByThePage } from "@/lib/errors";
import { helpForError } from "@/lib/help";
import { useI18n } from "@/lib/i18n";
import { TIDYING } from "@/lib/prints";

type Printed = Tidying["files"][number];

/** How a removal went: what is gone, and what is not, with why. */
interface Outcome {
  removed: Printed[];
  failed: { path: string; error: unknown }[];
}

const sizeOf = (files: Printed[]) =>
  files.reduce((sum, file) => sum + file.size_bytes, 0);

/** The first ones, until there is room enough; none where there is already. */
function enoughOf({ files, short_by_bytes }: Tidying): Set<string> {
  const paths = new Set<string>();
  let missing = short_by_bytes;
  for (const file of files) {
    if (missing <= 0) break;
    paths.add(file.path);
    missing -= file.size_bytes;
  }
  return paths;
}

/** Offers to remove files already printed. None goes unless it is ticked, and
 * the button pressed. */
export function TidyDialog({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const { t, date, fileSize } = useI18n();
  const queryClient = useQueryClient();
  const reading = useQuery({
    queryKey: TIDYING,
    queryFn: () => api.tidying(),
    enabled: open,
    // As the list of the files. Not once it failed: the same error would be
    // announced again each time.
    refetchInterval: (query) =>
      query.state.status === "error" ? false : 10_000,
  });
  // What was read before the window opened is not shown: it may be old.
  const [openedAt, setOpenedAt] = useState(Infinity);
  const data = reading.dataUpdatedAt >= openedAt ? reading.data : undefined;
  const error = reading.isFetching ? null : reading.error;
  // Those that are ticked; null until the list is there.
  const [chosen, setChosen] = useState<Set<string> | null>(null);
  // How many are being removed, and which one it has come to.
  const [progress, setProgress] = useState<{
    number: number;
    count: number;
  } | null>(null);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  // What is left to do once the reader has said that the printer is off.
  const [question, setQuestion] = useState<{
    reason: ReactNode;
    left: Printed[];
    soFar: Outcome;
  } | null>(null);
  // Known at once, where `progress` is only once the page is drawn again.
  const underWay = useRef<{ stopped: boolean } | null>(null);

  useEffect(() => {
    if (!open) return;
    setOpenedAt(Date.now());
    setChosen(null);
    setOutcome(null);
    queryClient.invalidateQueries({ queryKey: TIDYING });
    return () => {
      setOpenedAt(Infinity);
      // Closing the window, or leaving the page, spares what is still there;
      // opening it again changes nothing to that.
      if (underWay.current) underWay.current.stopped = true;
    };
  }, [open, queryClient]);

  // Ticked once: no other gets ticked by itself when the list changes.
  useEffect(() => {
    if (data) setChosen((now) => now ?? enoughOf(data));
  }, [data]);

  const ticked = chosen ?? (data ? enoughOf(data) : new Set<string>());
  const picked = data?.files.filter((file) => ticked.has(file.path)) ?? [];
  const tick = (path: string, on: boolean) => {
    const next = new Set(ticked);
    if (on) next.add(path);
    else next.delete(path);
    setChosen(next);
  };

  const freed = ({ removed }: Outcome) =>
    removed.length === 0
      ? t("tidy.removed.none")
      : t(removed.length === 1 ? "tidy.removed.one" : "tidy.removed.many", {
          count: removed.length,
          size: fileSize(sizeOf(removed)),
        });

  /** Says how it went, and has the lists read again. */
  const over = ({ removed, failed }: Outcome, stopped = false) => {
    queryClient.invalidateQueries({ queryKey: ["files"] });
    // They say which files are gone.
    queryClient.invalidateQueries({ queryKey: ["history"] });
    queryClient.invalidateQueries({ queryKey: ["lastPrint"] });
    if (failed.length === 0 || stopped) {
      if (failed.length > 0) {
        const files = failed.map(({ path }) => path).join(", ");
        toast.error(
          `${freed({ removed, failed })} ${t("tidy.failed.which", { files })}`,
          helpForError(failed[0].error),
        );
      } else if (removed.length > 0) {
        toast.success(freed({ removed, failed }));
      }
      if (!stopped) onOpenChange(false);
      return;
    }
    setOutcome({ removed, failed });
    // Those that are still there stay ticked, to try again.
    const gone = new Set(removed.map(({ path }) => path));
    setChosen(
      (now) =>
        new Set(
          [...(now ?? []), ...failed.map(({ path }) => path)].filter(
            (path) => !gone.has(path),
          ),
        ),
    );
  };

  const remove = async (
    files: Printed[],
    ignoreUnreachablePrinter: boolean,
    { removed, failed }: Outcome = { removed: [], failed: [] },
  ) => {
    if (underWay.current || files.length === 0) return;
    const run = { stopped: false };
    underWay.current = run;
    setQuestion(null);
    setOutcome(null);
    // What is ticked stays so, though the list is read again meanwhile.
    setChosen(new Set(files.map((file) => file.path)));
    const before = removed.length + failed.length;
    const count = before + files.length;
    try {
      for (const [index, file] of files.entries()) {
        if (run.stopped) break;
        setProgress({ number: before + index + 1, count });
        try {
          await api.deleteFile(file.path, {
            ignoreUnreachablePrinter,
            version: file.version,
          });
          removed = [...removed, file];
        } catch (failure) {
          if (saidByThePage(failure)) return;
          if (
            failure instanceof ApiError &&
            failure.canBeOverridden &&
            !ignoreUnreachablePrinter &&
            !run.stopped
          ) {
            // The printer sent nothing back: the reader decides, once for
            // all that is left.
            setQuestion({
              reason: <ErrorLine error={failure} />,
              left: files.slice(index),
              soFar: { removed, failed },
            });
            return;
          }
          failed = [...failed, { path: file.path, error: failure }];
          // Meepearl cannot be reached: nor could it be for the others.
          if (!(failure instanceof ApiError) || failure.code === "network")
            break;
        }
      }
    } finally {
      underWay.current = null;
      setProgress(null);
    }
    over({ removed, failed }, run.stopped);
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        className="sm:max-w-lg"
        // On the window itself: what it says comes before the boxes to tick.
        onOpenAutoFocus={(event) => {
          event.preventDefault();
          (event.currentTarget as HTMLElement).focus();
        }}
      >
        <DialogHeader>
          <DialogTitle>{t("tidy.title")}</DialogTitle>
          <DialogDescription>
            {data && data.files.length === 0 ? t("tidy.none") : t("tidy.text")}
          </DialogDescription>
        </DialogHeader>

        {!data &&
          (error && !saidByThePage(error) ? (
            <p role="alert" className="leading-relaxed text-danger">
              <ErrorLine error={error} />
            </p>
          ) : (
            <p
              role="status"
              className="flex items-center gap-2 text-sm text-muted-foreground"
            >
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
              {t("files.loading")}
            </p>
          ))}

        {data && data.files.length > 0 && (
          <ul
            aria-label={t("tidy.files")}
            className="max-h-[40dvh] divide-y overflow-y-auto rounded-md border"
          >
            {data.files.map((file) => (
              <li key={file.path}>
                <label className="flex min-h-11 cursor-pointer items-start gap-3 px-3 py-2.5 hover:bg-muted">
                  <input
                    type="checkbox"
                    checked={ticked.has(file.path)}
                    // Not switched off, which would drop the focus it has.
                    aria-disabled={progress !== null}
                    onChange={(event) => {
                      if (!underWay.current)
                        tick(file.path, event.target.checked);
                    }}
                    className="mt-0.5 h-5 w-5 shrink-0 accent-signal-ink ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                  />
                  <span className="min-w-0 flex-1">
                    <span className="block font-medium [overflow-wrap:anywhere]">
                      {file.path}
                    </span>{" "}
                    <span className="block text-sm text-muted-foreground">
                      {[
                        fileSize(file.size_bytes),
                        t("prints.last", { date: date(file.last_end_time) }),
                        file.prints === 1
                          ? t("prints.once")
                          : t("prints.times", { count: file.prints }),
                      ].join(" · ")}
                    </span>
                  </span>
                </label>
              </li>
            ))}
          </ul>
        )}

        {/* There before it has anything to say, so that it is read out. */}
        <div role="status" className="grid gap-2 empty:absolute">
          {outcome && (
            <>
              <p className="font-medium">{freed(outcome)}</p>
              <p className="font-medium text-danger">{t("tidy.failed")}</p>
              <ul className="grid gap-1.5 text-sm leading-relaxed">
                {outcome.failed.map((one) => (
                  <li key={one.path} className="[overflow-wrap:anywhere]">
                    <span className="font-medium">{one.path}</span>
                    {" – "}
                    <ErrorLine error={one.error} />
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>

        {data && !progress && (
          <p aria-live="polite" className="text-sm text-muted-foreground">
            {picked.length > 0
              ? t("tidy.frees", {
                  size: fileSize(sizeOf(picked)),
                  free: fileSize(data.free_bytes + sizeOf(picked)),
                })
              : t("files.free", { size: fileSize(data.free_bytes) })}
          </p>
        )}

        <DialogFooter>
          <Button
            type="button"
            variant="secondary"
            onClick={() => onOpenChange(false)}
          >
            {t(
              progress
                ? "tidy.stop"
                : data?.files.length === 0
                  ? "common.close"
                  : "common.cancel",
            )}
          </Button>
          {data && data.files.length > 0 && (
            <Button
              type="button"
              variant="destructive"
              aria-disabled={progress !== null || picked.length === 0}
              onClick={() => remove(picked, false)}
            >
              {progress ? (
                <>
                  <Loader2 className="animate-spin" aria-hidden />
                  {t("tidy.removing", progress)}
                </>
              ) : picked.length === 0 ? (
                t("tidy.remove")
              ) : picked.length === 1 ? (
                t("tidy.remove.one")
              ) : (
                t("tidy.remove.many", { count: picked.length })
              )}
            </Button>
          )}
        </DialogFooter>
      </DialogContent>

      <PrinterOffDialog
        reason={question?.reason ?? null}
        about={question?.left[0].path}
        more={
          question && question.left.length > 1
            ? t("tidy.printerOff")
            : undefined
        }
        confirmLabel={t("printerOff.delete")}
        onConfirm={() =>
          question && remove(question.left, true, question.soFar)
        }
        onCancel={() => {
          if (!question) return;
          setQuestion(null);
          // What went before it is gone all the same.
          const { removed, failed } = question.soFar;
          if (removed.length + failed.length > 0) over(question.soFar);
        }}
      />
    </Dialog>
  );
}
