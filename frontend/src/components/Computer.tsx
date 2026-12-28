import { useContext, useRef, useState } from "react";
import { Loader2, PowerOff, RotateCcw } from "lucide-react";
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
import { AccessContext } from "@/lib/access";
import { api, ApiError } from "@/lib/api";
import { helpForError } from "@/lib/help";
import { errorText, saidByThePage } from "@/lib/errors";
import { useI18n } from "@/lib/i18n";

type Action = "shutdown" | "reboot";

/** In the settings: shuts down or restarts the computer Meepearl runs on. */
export function Computer() {
  const { t, lang } = useI18n();
  // Seen from the Internet, the computer refuses both unless its owner
  // allowed them: what would be refused is not offered.
  const allowed = useContext(AccessContext)?.hostCommands ?? true;
  const [asked, setAsked] = useState<Action | null>(null);
  // A print goes on: whether the reader said that it is to be lost.
  const [losing, setLosing] = useState<{ agreed: boolean } | null>(null);
  const [asking, setAsking] = useState(false);
  // Known at once: two presses can come before the page is drawn again.
  const underWay = useRef(false);

  const open = (action: Action) => {
    setLosing(null);
    setAsked(action);
  };

  const carryOut = async (action: Action) => {
    if (underWay.current || (losing && !losing.agreed)) return;
    underWay.current = true;
    setAsking(true);
    try {
      if (action === "shutdown") await api.hostShutdown(losing !== null);
      else await api.hostReboot(losing !== null);
      toast.success(
        t(action === "shutdown" ? "power.shuttingDown" : "power.rebooting"),
      );
    } catch (error) {
      if (error instanceof ApiError && error.code === "print_would_be_lost") {
        setLosing({ agreed: false });
        return;
      }
      // The computer answers before it goes down. No answer may be it
      // going down all the same, or it never having been asked: said as
      // such, so that it is not unplugged while running.
      const unanswered = error instanceof ApiError && error.code === "network";
      if (!saidByThePage(error)) {
        toast.error(
          unanswered ? t("power.noAnswer") : errorText(error, t, lang),
          helpForError(error),
        );
      }
    } finally {
      underWay.current = false;
      setAsking(false);
    }
    setAsked(null);
  };

  if (!allowed) {
    return <p className="leading-relaxed">{t("power.localOnly")}</p>;
  }
  return (
    <>
      <div className="flex flex-wrap gap-3">
        <Button
          variant="secondary"
          className="gap-2"
          onClick={() => open("reboot")}
        >
          <RotateCcw className="h-4 w-4" aria-hidden />
          {t("power.reboot")}
        </Button>
        <Button
          variant="secondary"
          className="gap-2"
          onClick={() => open("shutdown")}
        >
          <PowerOff className="h-4 w-4" aria-hidden />
          {t("power.shutdown")}
        </Button>
      </div>
      <Dialog open={asked !== null} onOpenChange={() => setAsked(null)}>
        {asked && (
          <DialogContent className="sm:max-w-md">
            <DialogHeader>
              <DialogTitle>{t(`power.${asked}.title`)}</DialogTitle>
              <DialogDescription className="text-base leading-relaxed">
                {t(`power.${asked}.text`)}
              </DialogDescription>
            </DialogHeader>
            {/* There before it has anything to say, so that it is read out. */}
            <div role="alert">
              {losing && (
                <p className="font-medium text-danger">{t("power.losing")}</p>
              )}
            </div>
            {losing && (
              // Something else to press than what was pressed just before.
              <label className="flex min-h-11 items-center gap-3">
                <input
                  type="checkbox"
                  checked={losing.agreed}
                  onChange={(event) =>
                    setLosing({ agreed: event.target.checked })
                  }
                  className="h-5 w-5 shrink-0 accent-signal-ink ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                />
                {t("power.losing.agree")}
              </label>
            )}
            {/* The printer is asked first, and may be long to answer. */}
            <p role="status" className="text-muted-foreground empty:absolute">
              {asking && t("power.asking")}
            </p>
            <DialogFooter className="gap-2 sm:gap-0">
              {/* First, for a hasty Enter to stop nothing. */}
              <Button
                type="button"
                variant="secondary"
                autoFocus
                onClick={() => setAsked(null)}
              >
                {t("common.cancel")}
              </Button>
              <Button
                type="button"
                variant={losing ? "destructive" : "default"}
                className="gap-2"
                aria-disabled={asking || (losing !== null && !losing.agreed)}
                onClick={() => carryOut(asked)}
              >
                {asking && (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                )}
                {t(`power.${asked}`)}
              </Button>
            </DialogFooter>
          </DialogContent>
        )}
      </Dialog>
    </>
  );
}
