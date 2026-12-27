import { useEffect, useRef, useState } from "react";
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
  TriangleAlert,
  Loader2,
} from "lucide-react";
import {
  api,
  ApiError,
  type FileEntry,
  type Misfit,
  type WarmthQuestion,
} from "@/lib/api";
import { errorText, saidByThePage } from "@/lib/errors";
import { useI18n } from "@/lib/i18n";
import { outcomesOf, WAITING } from "@/lib/prints";
import { MoveDialog } from "@/components/MoveDialog";
import { PrinterOffDialog } from "@/components/PrinterOffDialog";
import { WarmthDialog } from "@/components/WarmthDialog";
import { FilmNotice } from "@/components/Upkeep";
import { VatResin } from "@/components/Resins";
import { toast } from "@/components/ui/sonner";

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
  const [printerOffReason, setPrinterOffReason] = useState<string | null>(null);
  // Whether the reader is being asked if the file is really to be deleted.
  const [askingToDelete, setAskingToDelete] = useState(false);
  const [moving, setMoving] = useState(false);
  // It is too cold, for one: whether to wait or to print all the same.
  const [question, setQuestion] = useState<WarmthQuestion | null>(null);
  // What is being done to the file: one thing at a time, each asked once
  // however often its button is pressed.
  const [busy, setBusy] = useState<"print" | "delete" | null>(null);
  // Known at once, where `busy` is only once the page is drawn again.
  const underWay = useRef(false);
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
    setQuestion(null);
  }, [shownPath]);

  const { data: details, dataUpdatedAt } = useQuery({
    queryKey: ["fileDetails", file?.path],
    queryFn: () => api.fileDetails(file!.path),
    enabled: !!file?.can_be_printed && open,
  });

  // The time it would end if started now moves on while the dialog is open.
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!open) return;
    setNow(Date.now());
    const timer = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(timer);
  }, [open]);

  // Whether to pause this print to see that it holds: as the settings say,
  // until the reader says otherwise for this one.
  const [checkAdhesion, setCheckAdhesion] = useState<boolean | null>(null);
  useEffect(() => setCheckAdhesion(null), [shownPath]);
  const adhesionDefault = details?.adhesion_check;

  if (!file) return null;

  // Say why something was refused. True when the file is no longer there,
  // or is a folder now: nothing more can be done with it, and the list
  // that showed it is old.
  const refused = (failure: unknown, path: string): boolean => {
    if (!saidByThePage(failure)) {
      toast.error(errorText(failure, words.current.t, words.current.lang));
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

  const previewUrl = api.filePreviewUrl(file.path, dataUpdatedAt);

  const handlePrint = async (warmth?: "wait" | "ignore") => {
    if (underWay.current) return;
    setQuestion(null);
    underWay.current = true;
    setBusy("print");
    try {
      await api.printerCommand(
        "start_print",
        file.path,
        checkAdhesion ?? undefined,
        warmth,
      );
    } catch (failure) {
      const asked =
        !warmth && failure instanceof ApiError ? failure.question : undefined;
      if (asked) {
        if (shownPathNow.current === file.path) setQuestion(asked);
        return;
      }
      // Unless the file is gone (or a folder now) the dialog stays open:
      // the reader can read why and try again.
      refused(failure, file.path);
      return;
    } finally {
      underWay.current = false;
      setBusy(null);
    }
    queryClient.invalidateQueries({ queryKey: WAITING });
    toast.success(
      words.current.t(warmth === "wait" ? "warmth.waiting" : "print.started"),
    );
    onOpenChange(false);
    navigate("/");
  };

  const deleteFile = async (
    path: string,
    name: string,
    ignoreUnreachablePrinter: boolean,
  ) => {
    if (underWay.current) return;
    underWay.current = true;
    setPrinterOffReason(null);
    setBusy("delete");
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
        setPrinterOffReason(
          errorText(err, words.current.t, words.current.lang),
        );
        return;
      }
      // The server says why, e.g. the file is being printed. Unless the
      // file is gone the dialog stays open so the user can read it and
      // try again.
      refused(err, path);
      return;
    } finally {
      underWay.current = false;
      setBusy(null);
    }
    toast.success(words.current.t("file.deleted", { file: name }));
    queryClient.invalidateQueries({ queryKey: ["files"] });
    if (shownPathNow.current === path) {
      onOpenChange(false);
    }
  };

  const resin =
    details?.resin_volume_ml != null
      ? `${number(details.resin_volume_ml, 1)}\u00a0ml`
      : details?.resin_weight_g != null
        ? `${number(details.resin_weight_g, 1)}\u00a0g`
        : null;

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
          <DialogTitle className="break-all font-mono text-base">
            {file.filename}
          </DialogTitle>
          <DialogDescription>
            {file.can_be_printed
              ? t("file.details.printable")
              : t("file.details.other")}
          </DialogDescription>
        </DialogHeader>

        <Button
          variant="outline"
          size="sm"
          className="gap-1.5 justify-self-start"
          aria-disabled={busy !== null}
          onClick={() => {
            if (!busy) setMoving(true);
          }}
        >
          <Pencil className="h-3.5 w-3.5" aria-hidden />
          {t("move.open")}
        </Button>

        {file.can_be_printed && (
          <>
            {/* There before it has anything to say, so that it is read out. */}
            <div role="status" className="empty:absolute">
              {details?.misfit && <MisfitWarning misfit={details.misfit} />}
              {details?.vat_ml != null && (
                <p className="mt-2 text-sm text-muted-foreground first:mt-0">
                  {t("file.vat", { volume: number(details.vat_ml, 0) })}
                </p>
              )}
            </div>
            <div className="mx-auto flex h-[min(28vh,18rem)] w-full items-center justify-center overflow-hidden rounded-md border bg-muted">
              {/* Asked for once the details are known, under an address
                  of its own: a file replaced under the same name does not
                  show the picture of the one before. */}
              {details && (
                <img
                  key={previewUrl}
                  src={previewUrl}
                  alt={t("file.preview")}
                  className="h-full w-full object-contain"
                  onError={(e) => {
                    const el = e.target as HTMLImageElement;
                    el.style.display = "none";
                  }}
                />
              )}
            </div>

            {details && (
              <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                <MetaItem
                  icon={Layers}
                  label={t("file.layers")}
                  value={`${details.layer_count}`}
                />
                <MetaItem
                  icon={Clock}
                  label={t("file.time")}
                  value={duration(details.print_time_secs)}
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
                    value={clock(
                      Math.round(now / 1000) + details.print_time_secs,
                    )}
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

            {details && <FilmNotice layers={details.layer_count} />}

            <VatResin last={details?.prints?.last_resin} />

            {adhesionDefault != null && (
              <div className="flex items-start gap-3">
                <input
                  id="check-adhesion"
                  type="checkbox"
                  checked={checkAdhesion ?? adhesionDefault}
                  aria-describedby="check-adhesion-hint"
                  onChange={(event) => setCheckAdhesion(event.target.checked)}
                  className="mt-0.5 h-5 w-5 shrink-0 accent-primary ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                />
                <div className="min-w-0 text-sm">
                  <label htmlFor="check-adhesion" className="font-medium">
                    {t("file.adhesion")}
                  </label>
                  <p id="check-adhesion-hint" className="text-muted-foreground">
                    {t("file.adhesion.hint")}
                  </p>
                </div>
              </div>
            )}
          </>
        )}

        {/* Apart, and deleting on the quieter side: one cannot be undone. */}
        <DialogFooter className="gap-2 sm:justify-between sm:gap-0">
          <Button
            variant="ghost"
            className="gap-2 text-muted-foreground"
            aria-disabled={busy !== null}
            onClick={() => {
              if (!busy) setAskingToDelete(true);
            }}
          >
            {busy === "delete" ? (
              spinner
            ) : (
              <Trash2 className="h-4 w-4" aria-hidden />
            )}
            {busy === "delete" ? t("file.deleting") : t("file.delete")}
          </Button>
          {file.can_be_printed && (
            <Button
              className="gap-2"
              aria-disabled={busy !== null}
              onClick={() => handlePrint()}
            >
              {busy === "print" ? (
                spinner
              ) : (
                <Play className="h-4 w-4" aria-hidden />
              )}
              {busy === "print"
                ? t("file.starting")
                : details?.misfit
                  ? t("file.print.anyway")
                  : t("file.print")}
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
            <DialogDescription className="break-all">
              {t("file.delete.text", { file: file.filename })}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="gap-2 sm:gap-0">
            <Button
              type="button"
              variant="ghost"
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

      <WarmthDialog
        question={question}
        onWait={() => handlePrint("wait")}
        onNow={() => handlePrint("ignore")}
        onCancel={() => setQuestion(null)}
      />

      <PrinterOffDialog
        reason={printerOffReason}
        confirmLabel={t("printerOff.delete")}
        onConfirm={() => deleteFile(file.path, file.filename, true)}
        onCancel={() => setPrinterOffReason(null)}
      />
    </Dialog>
  );
}

function MisfitWarning({ misfit }: { misfit: Misfit }) {
  const { t, number } = useI18n();
  const size = misfit.differs === "size";
  const sides = (values: number[]) =>
    values.map((v) => (size ? number(v, 1) : `${v}`)).join("\u00a0×\u00a0") +
    (size ? "\u00a0mm" : "");
  return (
    <div className="flex gap-3 rounded-md border border-danger p-3 text-sm">
      <TriangleAlert className="h-5 w-5 shrink-0 text-danger" aria-hidden />
      <div className="min-w-0 [overflow-wrap:anywhere]">
        <p className="font-semibold">
          {misfit.sliced_for
            ? t("file.misfit.for", { printer: misfit.sliced_for })
            : t("file.misfit")}
        </p>
        <p className="mt-1 text-muted-foreground">
          {t(size ? "file.misfit.size" : "file.misfit.resolution", {
            file: sides(misfit.file),
            printer: sides(misfit.printer),
          })}
        </p>
      </div>
    </div>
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
    <div className="rounded-md border bg-card p-2 text-center">
      <Icon className="mx-auto h-4 w-4 text-muted-foreground" aria-hidden />
      <dt className="mt-1 text-xs text-muted-foreground">{label}</dt>
      <dd className="font-mono text-sm font-medium">{value}</dd>
    </div>
  );
}
