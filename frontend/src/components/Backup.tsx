import { useRef, useState, type ChangeEvent } from "react";
import { Download, Loader2, Upload } from "lucide-react";
import { Link } from "react-router";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ErrorLine } from "@/components/WhatToDo";
import { useFromInternet } from "@/lib/access";
import { api, type Restored } from "@/lib/api";
import {
  backupFileName,
  readBackup,
  TYPED_IN,
  type Backup as Read,
} from "@/lib/backup";
import { saidByThePage } from "@/lib/errors";
import { useI18n, type TextKey } from "@/lib/i18n";
import { saveAs } from "@/lib/save";

/** In the settings: all of them in a file, and back. */
export function Backup({
  restored,
  restarting,
  onRestored,
}: {
  /** What came of the last one put back. */
  restored: Restored | null;
  /** Meepearl is awaited. */
  restarting: boolean;
  onRestored: (answer: Restored) => void;
}) {
  const { t, moment } = useI18n();
  const fromInternet = useFromInternet();
  const [picked, setPicked] = useState<Read | null>(null);
  const [doing, setDoing] = useState<"saving" | "restoring" | null>(null);
  const [wrong, setWrong] = useState<TextKey | { failure: unknown } | null>(
    null,
  );
  // Known at once: two presses can come before the page is drawn again.
  const underWay = useRef(false);
  const input = useRef<HTMLInputElement>(null);
  const outcome = useRef<HTMLDivElement>(null);
  const isDone = useRef(false);
  const busy = doing !== null || restarting;

  if (fromInternet) {
    return <p className="leading-relaxed">{t("backup.localOnly")}</p>;
  }

  const once = async (
    what: "saving" | "restoring",
    work: () => Promise<void>,
  ) => {
    if (underWay.current || restarting) return;
    underWay.current = true;
    setDoing(what);
    setWrong(null);
    try {
      await work();
    } catch (failure) {
      if (saidByThePage(failure)) setPicked(null);
      else setWrong({ failure });
    } finally {
      underWay.current = false;
      setDoing(null);
    }
  };

  const save = () =>
    once("saving", async () =>
      saveAs(await api.backup(), backupFileName(new Date())),
    );

  const read = async (event: ChangeEvent<HTMLInputElement>) => {
    const given = event.target.files?.[0];
    // Emptied, for the same file to be picked again.
    event.target.value = "";
    if (!given) return;
    setWrong(null);
    try {
      const found = await readBackup(given);
      isDone.current = false;
      setPicked(found);
      if (!found) setWrong("backup.notOne");
    } catch {
      setWrong("error.file_read_failed");
    }
  };

  // Once it is asked for there is no going back: the window stays until it is
  // known what came of it.
  const giveUp = () => {
    if (doing !== "restoring") setPicked(null);
  };

  const restore = ({ content }: Read) =>
    once("restoring", async () => {
      const answer = await api.restore(content);
      isDone.current = true;
      setPicked(null);
      onRestored(answer);
    });

  const alert = wrong && (
    <p role="alert" className="leading-relaxed text-danger">
      {typeof wrong === "string" ? (
        t(wrong)
      ) : (
        <ErrorLine error={wrong.failure} />
      )}
    </p>
  );
  const spinner = <Loader2 className="h-4 w-4 animate-spin" aria-hidden />;
  return (
    <>
      <p className="text-base leading-relaxed text-muted-foreground">
        {t("backup.intro")}
      </p>
      <div className="flex flex-wrap gap-3">
        <Button
          variant="secondary"
          className="gap-2"
          aria-disabled={busy}
          aria-describedby="backup-left-out"
          onClick={save}
        >
          {doing === "saving" ? (
            spinner
          ) : (
            <Download className="h-4 w-4" aria-hidden />
          )}
          {t("backup.save")}
        </Button>
        <input
          ref={input}
          type="file"
          accept=".json,application/json"
          hidden
          data-testid="backup-file"
          onChange={read}
        />
        <Button
          variant="secondary"
          className="gap-2"
          aria-disabled={busy}
          onClick={() => {
            if (!busy) input.current?.click();
          }}
        >
          <Upload className="h-4 w-4" aria-hidden />
          {t("backup.pick")}
        </Button>
      </div>
      <p
        id="backup-left-out"
        className="text-sm leading-relaxed text-muted-foreground"
      >
        {t("backup.leftOut")}
      </p>
      {!picked && alert}
      {/* There before it has anything to say, so that it is read out. */}
      <div
        ref={outcome}
        role="status"
        tabIndex={-1}
        className="grid gap-3 text-base leading-relaxed empty:absolute focus:outline-none"
      >
        {restored && (
          <>
            <p className="font-medium">{t("backup.done")}</p>
            {restored.to_type_again.length > 0 && (
              <div>
                <p>{t("backup.again")}</p>
                <ul className="mt-1 grid list-disc gap-1 pl-5">
                  {restored.to_type_again.map((part) => (
                    <li key={part}>
                      {t(`backup.again.${part}`)} (
                      {/* Nothing could be kept there just yet. */}
                      {restarting ? (
                        t(TYPED_IN[part].title)
                      ) : (
                        <Link
                          to={`/settings/${TYPED_IN[part].tab}`}
                          className="rounded-sm font-semibold text-signal-ink underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                        >
                          {t(TYPED_IN[part].title)}
                        </Link>
                      )}
                      )
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {!restored.restarts && <p>{t("settings.restartByHand")}</p>}
            {restored.restarts && restarting && (
              <p>{t("settings.restarted")}</p>
            )}
          </>
        )}
      </div>
      <Dialog open={picked !== null} onOpenChange={giveUp}>
        {picked && (
          <DialogContent
            className="sm:max-w-md"
            onCloseAutoFocus={(event) => {
              if (!isDone.current) return;
              // What came of it is there to be read.
              isDone.current = false;
              event.preventDefault();
              outcome.current?.focus();
            }}
          >
            <DialogHeader>
              <DialogTitle>{t("backup.ask.title")}</DialogTitle>
              <DialogDescription className="text-base leading-relaxed">
                {t("backup.ask.text", { date: moment(picked.madeAt) })}{" "}
                {t("backup.ask.first")}
              </DialogDescription>
            </DialogHeader>
            {alert}
            <DialogFooter>
              {/* First, for a hasty Enter to change nothing. */}
              <Button
                type="button"
                variant="secondary"
                autoFocus
                aria-disabled={doing === "restoring"}
                onClick={giveUp}
              >
                {t("common.cancel")}
              </Button>
              <Button
                type="button"
                className="gap-2"
                aria-disabled={busy}
                onClick={() => restore(picked)}
              >
                {doing === "restoring" && spinner}
                {t("backup.restore")}
              </Button>
            </DialogFooter>
          </DialogContent>
        )}
      </Dialog>
    </>
  );
}
