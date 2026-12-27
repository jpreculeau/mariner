import type { ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  Eye,
  Flag,
  HelpCircle,
  Loader2,
  Thermometer,
  type LucideIcon,
} from "lucide-react";
import { MisfitWarning } from "@/components/MisfitWarning";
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
import { WarmthDialog } from "@/components/WarmthDialog";
import { useStartPrint } from "@/hooks/use-start-print";
import { api, type FileDetailsResponse, type FileEntry } from "@/lib/api";
import { errorText, saidByThePage } from "@/lib/errors";
import { useI18n } from "@/lib/i18n";
import { fullName } from "@/lib/printerModels";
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

/** What Mariner knows before the print: only what was looked at is ticked. */
function Known({ details }: { details: FileDetailsResponse }) {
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
      {details.misfit && <MisfitWarning misfit={details.misfit} />}
      {details.vat_ml !== null && (
        <p className="font-medium">
          {t("file.vat", { volume: number(details.vat_ml, 0) })}
        </p>
      )}
      <FilmNotice layers={details.layer_count} />
      <ul className="grid gap-2">
        {details.fits && printer && (
          <Line icon={Check}>
            {t("start.fits", { printer: fullName(printer) })}
          </Line>
        )}
        {resin && details.vat_ml === null && (
          <Line icon={Check}>
            {t(holds ? "start.vatHolds" : "start.resin", { resin })}
          </Line>
        )}
        {warmth && (
          <Line icon={Thermometer}>
            {`${number(warmth.degrees, 1)}\u00a0${warmth.unit}`}
          </Line>
        )}
        {details.print_time_secs > 0 && (
          <Line icon={Flag}>
            {t("start.endsAt", {
              time: clock(
                Math.round(Date.now() / 1000) + details.print_time_secs,
              ),
            })}
          </Line>
        )}
        {details.adhesion_check && (
          <Line icon={Eye}>{t("start.adhesion")}</Line>
        )}
      </ul>
    </>
  );
}

/**
 * Asked before a print is started from the dashboard: what Mariner knows of
 * it, and the one thing that it cannot see.
 */
export function StartDialog({
  file,
  onClose,
}: {
  file: FileEntry;
  onClose: () => void;
}) {
  const { t, lang } = useI18n();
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
  const { start, starting, question, dropQuestion } = useStartPrint({
    path: file.path,
    onStarted: () => {
      onClose();
      queryClient.invalidateQueries({ queryKey: ["printStatus"] });
    },
    onRefused: (refusal) => {
      if (!saidByThePage(refusal)) toast.error(errorText(refusal, t, lang));
      // Gone, for one: what offered it is old.
      queryClient.invalidateQueries({ queryKey: ["files"] });
      queryClient.invalidateQueries({ queryKey: ["lastPrint"] });
    },
  });
  // Not before what is known of it is there to be read.
  const waits = starting || !(details || error);
  return (
    <>
      <Dialog open onOpenChange={onClose}>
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
                {details ? (
                  <Known details={details} />
                ) : error ? (
                  !saidByThePage(error) && (
                    <p role="alert" className="text-danger">
                      {errorText(error, t, lang)}
                    </p>
                  )
                ) : (
                  <Loader2
                    className="h-5 w-5 animate-spin text-signal-ink"
                    aria-hidden
                  />
                )}
                <p className="flex gap-3 font-medium">
                  <HelpCircle className="mt-1 h-4 w-4 shrink-0" aria-hidden />
                  {t("start.check")}
                </p>
              </div>
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="flex-col-reverse">
            {/* First, for a hasty Enter to start nothing. */}
            <Button
              type="button"
              variant="secondary"
              size="lg"
              autoFocus
              onClick={onClose}
            >
              {t("start.notYet")}
            </Button>
            <Button
              type="button"
              size="lg"
              className="gap-2"
              aria-disabled={waits}
              onClick={() => {
                if (!waits) start();
              }}
            >
              {starting && (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
              )}
              {t(
                starting
                  ? "file.starting"
                  : details?.misfit
                    ? "file.print.anyway"
                    : "start.yes",
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      <WarmthDialog
        question={question}
        checked
        onWait={() => start({ warmth: "wait" })}
        onNow={() => start({ warmth: "ignore" })}
        onCancel={dropQuestion}
      />
    </>
  );
}
