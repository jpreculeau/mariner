import { useEffect, useRef, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  DialogDescription,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import {
  Coins,
  Droplets,
  Flag,
  Pencil,
  Play,
  Layers,
  Clock,
  Ruler,
  Trash2,
  Loader2,
} from "lucide-react";
import { api, ApiError, type FileEntry } from "@/lib/api";
import { ErrorLine, WhatToDo } from "@/components/WhatToDo";
import { helpForError } from "@/lib/help";
import { errorText, saidByThePage } from "@/lib/errors";
import { useI18n } from "@/lib/i18n";
import { formatCount } from "@/lib/i18n/core";
import { outcomesOf, resinOf } from "@/lib/prints";
import { FileWarnings } from "@/components/FileWarnings";
import { More } from "@/components/More";
import { MoveDialog } from "@/components/MoveDialog";
import { PrinterOffDialog } from "@/components/PrinterOffDialog";
import { StartDialog } from "@/components/StartDialog";
import { FilmNotice } from "@/components/Upkeep";
import { toast } from "@/components/ui/sonner";
import { useGoneThrough } from "@/hooks/use-gone-through";
import { usePrintStatus } from "@/hooks/use-print-status";

interface FileDetailDialogProps {
  file: FileEntry | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function FileDetailDialog({
  file,
  open,
  onOpenChange,
}: FileDetailDialogProps) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { t, lang, duration, number, money, clock, date } = useI18n();
  // Why the server refused a deletion that the user may still confirm. It
  // is always about the file on screen: it is set only for that file, and
  // withdrawn as soon as another one is shown or the dialog is closed.
  const [printerOffReason, setPrinterOffReason] = useState<ReactNode>(null);
  // Whether the reader is being asked if the file is really to be deleted.
  const [askingToDelete, setAskingToDelete] = useState(false);
  const [moving, setMoving] = useState(false);
  const [starting, setStarting] = useState(false);
  const [deleting, setDeleting] = useState(false);
  // The words of the moment, for an answer that comes seconds later.
  const words = useRef({ t, lang });
  words.current = { t, lang };

  // The file on screen right now. An answer can come seconds after the
  // request, when the user has closed the dialog or opened another file.
  const shownPath = open && file ? file.path : null;
  const shownPathNow = useRef(shownPath);
  shownPathNow.current = shownPath;

  useEffect(() => {
    setPrinterOffReason(null);
    setAskingToDelete(false);
    setMoving(false);
    setStarting(false);
  }, [shownPath]);

  // Say why something was refused. True when the file is no longer there,
  // or is a folder now: nothing more can be done with it, and the list
  // that showed it is old.
  const refused = (failure: unknown, path: string): boolean => {
    if (!saidByThePage(failure)) {
      toast.error(
        errorText(failure, words.current.t, words.current.lang),
        helpForError(failure),
      );
    }
    if (
      !(failure instanceof ApiError) ||
      (failure.code !== "file_gone" && failure.code !== "name_is_a_folder")
    ) {
      return false;
    }
    queryClient.invalidateQueries({ queryKey: ["files"] });
    if (shownPathNow.current === path) onOpenChange(false);
    return true;
  };

  // Such a printer is given no print.
  const onlyWatched = usePrintStatus(false).data?.only_watched;

  // One thing is done to the file at a time, each asked once however often
  // its button is pressed.
  const underWay = useRef(false);
  const busy = deleting;

  const { data: details, dataUpdatedAt } = useQuery({
    queryKey: ["fileDetails", file?.path],
    queryFn: () => api.fileDetails(file!.path),
    enabled: !!file?.can_be_printed && open,
  });
  useGoneThrough(["fileDetails", file?.path], open ? details : undefined);

  // The time it would end if started now moves on while the dialog is open.
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!open) return;
    setNow(Date.now());
    const timer = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(timer);
  }, [open]);

  if (!file) return null;

  const previewUrl = api.filePreviewUrl(file.path, dataUpdatedAt);

  const deleteFile = async (
    path: string,
    name: string,
    ignoreUnreachablePrinter: boolean,
  ) => {
    if (underWay.current) return;
    underWay.current = true;
    setPrinterOffReason(null);
    setDeleting(true);
    try {
      await api.deleteFile(path, { ignoreUnreachablePrinter });
    } catch (err) {
      if (
        err instanceof ApiError &&
        err.canBeOverridden &&
        !ignoreUnreachablePrinter &&
        shownPathNow.current === path
      ) {
        // The printer sent nothing back: the user decides.
        setPrinterOffReason(<ErrorLine error={err} />);
        return;
      }
      // The server says why, e.g. the file is being printed. Unless the
      // file is gone the dialog stays open so the user can read it and
      // try again.
      refused(err, path);
      return;
    } finally {
      underWay.current = false;
      setDeleting(false);
    }
    toast.success(words.current.t("file.deleted", { file: name }));
    queryClient.invalidateQueries({ queryKey: ["files"] });
    if (shownPathNow.current === path) {
      onOpenChange(false);
    }
  };

  const resin = details && resinOf(details, lang);
  const expectedSecs = details?.expected_secs ?? details?.print_time_secs ?? 0;

  const spinner = <Loader2 className="h-4 w-4 animate-spin" aria-hidden />;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        className="sm:max-w-md"
        // On the dialog itself, not on its first button: what the file is
        // comes before what can be done with it.
        onOpenAutoFocus={(event) => {
          event.preventDefault();
          (event.currentTarget as HTMLElement).focus();
        }}
      >
        <DialogHeader>
          <DialogTitle className="break-all text-lg">
            {file.filename}
          </DialogTitle>
          <DialogDescription>
            {file.can_be_printed
              ? t("file.details.printable")
              : t("file.details.other")}
            {!file.can_be_printed && (
              <span className="mt-1 block">
                {t("files.notPrintable")}.{" "}
                <WhatToDo at="troubleshooting.help-not-printable" />
              </span>
            )}
          </DialogDescription>
        </DialogHeader>

        {file.can_be_printed && (
          <>
            {/* There before it has anything to say, so that it is read out. */}
            <div role="status" className="grid gap-2 empty:absolute">
              {details && <FileWarnings details={details} />}
            </div>
            <div className="mx-auto flex h-[min(28vh,18rem)] w-full items-center justify-center overflow-hidden rounded-md border bg-muted">
              {/* Asked for once the details are known, under an address
                  of its own: a file replaced under the same name does not
                  show the picture of the one before. */}
              {details && <Preview key={previewUrl} url={previewUrl} />}
            </div>

            {details && (
              <dl className="grid grid-cols-[repeat(auto-fill,minmax(max(min(100%,calc(7.25rem*var(--letters))),calc((100%-1.5rem)/3)),1fr))] gap-3">
                <MetaItem
                  icon={Layers}
                  label={t("file.layers")}
                  value={formatCount(lang, details.layer_count)}
                />
                <MetaItem
                  icon={Clock}
                  label={t("file.time")}
                  value={duration(expectedSecs)}
                />
                <MetaItem
                  icon={Ruler}
                  label={t("file.height")}
                  value={`${number(details.height_mm || details.layer_height_mm * details.layer_count, 1)}\u00a0mm`}
                />
                {details.print_time_secs > 0 && (
                  <MetaItem
                    icon={Flag}
                    label={t("file.endsAt")}
                    value={clock(Math.round(now / 1000) + expectedSecs)}
                  />
                )}
                {resin && (
                  <MetaItem
                    icon={Droplets}
                    label={t("file.resin")}
                    value={resin}
                  />
                )}
                {details.resin_cost != null && (
                  <MetaItem
                    icon={Coins}
                    label={t("file.cost")}
                    value={
                      details.resin_currency
                        ? money(details.resin_cost, details.resin_currency)
                        : number(details.resin_cost, 2)
                    }
                  />
                )}
              </dl>
            )}
            {details?.expected_secs !== undefined && (
              <p className="text-sm text-muted-foreground">
                {t("file.time.corrected", {
                  duration: duration(details.print_time_secs),
                })}
              </p>
            )}

            {details?.prints && (
              <p className="text-sm text-muted-foreground">
                {outcomesOf(details.prints, t)}
                {" · "}
                {t("prints.last", { date: date(details.prints.last_end_time) })}
                {(file.last_modified ?? 0) > details.prints.last_end_time && (
                  <span className="block">{t("prints.changedSince")}</span>
                )}
              </p>
            )}

            {details && !details.inside.done && (
              <p className="text-sm text-muted-foreground">
                {t("file.notGoneThrough")}
              </p>
            )}

            {details && <FilmNotice layers={details.layer_count} />}
          </>
        )}

        {/* In sight however long the rest is. */}
        <DialogFooter className="sticky -bottom-6 -mx-6 -mb-6 flex-row flex-wrap items-center justify-between border-t bg-card px-6 py-3 sm:justify-between">
          <More
            label={t("common.more")}
            busy={busy ? t("file.deleting") : undefined}
          >
            <Button
              variant="ghost"
              className="justify-start"
              onClick={() => setMoving(true)}
            >
              <Pencil aria-hidden />
              {t("move.open")}
            </Button>
            <Button
              variant="ghost"
              className="justify-start text-danger"
              onClick={() => setAskingToDelete(true)}
            >
              <Trash2 aria-hidden />
              {t("file.delete")}
            </Button>
          </More>
          {file.can_be_printed && !onlyWatched && (
            <Button
              className="flex-1 sm:flex-none"
              aria-disabled={busy}
              onClick={() => {
                if (!busy) setStarting(true);
              }}
            >
              <Play aria-hidden />
              {t("file.print")}
            </Button>
          )}
        </DialogFooter>
      </DialogContent>

      <MoveDialog
        path={file.path}
        kind="file"
        open={moving}
        onOpenChange={setMoving}
        onMoved={() => onOpenChange(false)}
      />

      <Dialog open={askingToDelete} onOpenChange={setAskingToDelete}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>{t("file.delete.title")}</DialogTitle>
            <DialogDescription>
              {t("file.delete.text", { file: file.filename })}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              type="button"
              variant="secondary"
              autoFocus
              onClick={() => setAskingToDelete(false)}
            >
              {t("common.cancel")}
            </Button>
            <Button
              type="button"
              variant="destructive"
              onClick={() => {
                setAskingToDelete(false);
                deleteFile(file.path, file.filename, false);
              }}
            >
              {t("file.delete.confirm")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {starting && (
        <StartDialog
          file={file}
          onClose={(gone) => {
            setStarting(false);
            if (gone) onOpenChange(false);
          }}
          onStarted={() => {
            onOpenChange(false);
            navigate("/");
          }}
        />
      )}

      <PrinterOffDialog
        reason={printerOffReason}
        confirmLabel={t("printerOff.delete")}
        onConfirm={() => deleteFile(file.path, file.filename, true)}
        onCancel={() => setPrinterOffReason(null)}
      />
    </Dialog>
  );
}

/** As the slicer drew it: this is where one checks what will be printed. */
function Preview({ url }: { url: string }) {
  const { t } = useI18n();
  const [missing, setMissing] = useState(false);
  if (missing) return null;
  return (
    <img
      src={url}
      alt={t("file.preview")}
      className="max-h-full max-w-full rounded-sm object-contain"
      onError={() => setMissing(true)}
    />
  );
}

function MetaItem({
  icon: Icon,
  label,
  value,
}: {
  icon: React.ElementType;
  label: string;
  value: string;
}) {
  return (
    <div className="rounded-md bg-muted p-2 text-center">
      <Icon className="mx-auto h-4 w-4 text-muted-foreground" aria-hidden />
      <dt className="mt-1 text-sm text-muted-foreground">{label}</dt>
      <dd className="font-medium tabular-nums">{value}</dd>
    </div>
  );
}
