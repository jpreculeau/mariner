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
import { api, ApiError } from "@/lib/api";
import { ErrorLine } from "@/components/WhatToDo";
import { helpForError } from "@/lib/help";
import { errorText, saidByThePage } from "@/lib/errors";
import { useI18n } from "@/lib/i18n";

interface MoveDialogProps {
  /** The file or folder, by its path from the top folder. */
  path: string;
  kind: "file" | "folder";
  /** Why it has to stay as it is for now, if it has. */
  notNow?: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** It is there now. */
  onMoved: (path: string) => void;
}

/** Its folder ("." for the top one), its name, and how the name ends. */
function partsOf(path: string, kind: MoveDialogProps["kind"]) {
  const slash = path.lastIndexOf("/");
  const name = path.slice(slash + 1);
  // What the file is, which does not change with its name.
  const dot = kind === "file" ? name.lastIndexOf(".") : -1;
  const end = dot > 0 ? name.slice(dot) : "";
  return {
    folder: slash < 0 ? "." : path.slice(0, slash),
    name: name.slice(0, name.length - end.length),
    end,
  };
}

/** Asks for another name, another folder, or both. */
export function MoveDialog({
  path,
  kind,
  notNow,
  open,
  onOpenChange,
  onMoved,
}: MoveDialogProps) {
  const { t, lang } = useI18n();
  const queryClient = useQueryClient();
  const was = partsOf(path, kind);
  const [name, setName] = useState(was.name);
  const [folder, setFolder] = useState(was.folder);
  // Why it could not be done, until something is changed.
  const [error, setError] = useState<ReactNode>(null);
  const [printerOffReason, setPrinterOffReason] = useState<ReactNode>(null);
  const [busy, setBusy] = useState(false);
  // Known at once, where `busy` is only once the page is drawn again.
  const underWay = useRef(false);
  // What is on screen right now. An answer can come seconds after the
  // request, when the reader has given up or gone elsewhere.
  const shown = open ? path : null;
  const shownNow = useRef(shown);
  shownNow.current = shown;
  const nameRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const now = partsOf(path, kind);
    setName(now.name);
    setFolder(now.folder);
    setError(null);
    setPrinterOffReason(null);
  }, [path, kind, open]);

  const { data } = useQuery({
    queryKey: ["files", { folders: true }],
    queryFn: () => api.folders(),
    enabled: open,
  });
  // The one it is in is there at once, and where the list is cut short.
  const folders = [
    ...new Set([".", was.folder, ...(data?.folders ?? [])]),
  ].filter(
    (one) => kind === "file" || (one !== path && !one.startsWith(`${path}/`)),
  );

  const typed = name.trim();
  // Typed with its end or without, it is the same name.
  const wanted =
    was.end && typed.toLowerCase().endsWith(was.end.toLowerCase())
      ? typed
      : typed + was.end;
  const unchanged = wanted === was.name + was.end && folder === was.folder;

  const move = async (ignoreUnreachablePrinter: boolean) => {
    if (!typed || unchanged || underWay.current) return;
    if (notNow) {
      setError(notNow);
      nameRef.current?.focus();
      return;
    }
    underWay.current = true;
    setBusy(true);
    setError(null);
    setPrinterOffReason(null);
    try {
      const moved = await api.move(
        path,
        { name: wanted, folder },
        { ignoreUnreachablePrinter },
      );
      // What is known of its prints is under its new name.
      for (const queryKey of [["files"], ["history"], ["lastPrint"]]) {
        queryClient.invalidateQueries({ queryKey });
      }
      toast.success(t("move.done", { path: `/${moved.path}` }));
      if (shownNow.current !== path) return;
      onOpenChange(false);
      onMoved(moved.path);
    } catch (failure) {
      if (
        failure instanceof ApiError &&
        failure.canBeOverridden &&
        !ignoreUnreachablePrinter
      ) {
        if (shownNow.current !== path) return;
        setPrinterOffReason(<ErrorLine error={failure} />);
      } else if (!saidByThePage(failure)) {
        if (shownNow.current !== path) {
          toast.error(errorText(failure, t, lang), helpForError(failure));
          return;
        }
        // By the fields it is about, where it is read and stays.
        setError(<ErrorLine error={failure} />);
        nameRef.current?.focus();
      }
    } finally {
      underWay.current = false;
      setBusy(false);
    }
  };

  const field =
    "h-11 w-full min-w-0 rounded-lg border border-input bg-background px-4 py-1 text-base ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t(`move.title.${kind}`)}</DialogTitle>
          <DialogDescription>{t("move.text")}</DialogDescription>
        </DialogHeader>
        <form
          className="grid min-w-0 gap-4"
          onSubmit={(event) => {
            event.preventDefault();
            // Asked from within another dialog's page, it is not its own.
            event.stopPropagation();
            move(false);
          }}
        >
          <div className="grid min-w-0 gap-1.5">
            <label htmlFor="move-name" className="text-sm font-medium">
              {t("move.name")}
            </label>
            <div className="flex items-center gap-2">
              <input
                id="move-name"
                ref={nameRef}
                autoFocus
                autoComplete="off"
                value={name}
                aria-invalid={error !== null}
                aria-describedby="move-end move-error"
                onChange={(event) => {
                  setName(event.target.value);
                  setError(null);
                }}
                className={field}
              />
              {was.end && (
                <span
                  id="move-end"
                  className="shrink-0 font-mono text-sm text-muted-foreground"
                >
                  {was.end}
                </span>
              )}
            </div>
          </div>
          <div className="grid min-w-0 gap-1.5">
            <label htmlFor="move-folder" className="text-sm font-medium">
              {t("move.folder")}
            </label>
            <select
              id="move-folder"
              value={folder}
              onChange={(event) => {
                setFolder(event.target.value);
                setError(null);
              }}
              className={field}
            >
              {folders.map((one) => (
                <option key={one} value={one}>
                  {one === "." ? "/" : `/${one}`}
                </option>
              ))}
            </select>
          </div>
          {error && (
            <p
              id="move-error"
              role="alert"
              className="text-sm leading-relaxed text-danger"
            >
              {error}
            </p>
          )}
          <DialogFooter className="gap-2 sm:gap-0">
            <Button
              type="button"
              variant="ghost"
              onClick={() => onOpenChange(false)}
            >
              {t("common.cancel")}
            </Button>
            <Button
              type="submit"
              disabled={!typed || unchanged}
              // Said to be unavailable while it works rather than switched
              // off, which would drop the focus it has.
              aria-disabled={busy}
            >
              {busy && (
                <Loader2
                  className="mr-1.5 h-3.5 w-3.5 animate-spin"
                  aria-hidden
                />
              )}
              {t(busy ? "move.doing" : "move.do")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>

      <PrinterOffDialog
        reason={printerOffReason}
        confirmLabel={t("move.anyway")}
        onConfirm={() => move(true)}
        onCancel={() => setPrinterOffReason(null)}
      />
    </Dialog>
  );
}
