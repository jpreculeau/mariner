import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import type { WarmthQuestion } from "@/lib/api";
import { useAccess } from "@/lib/access";
import { useI18n } from "@/lib/i18n";

interface WarmthDialogProps {
  /** What the server asks. Null keeps the dialog closed. */
  question: WarmthQuestion | null;
  /** What is to be seen to first was asked already. */
  checked?: boolean;
  onWait: () => void;
  onNow: () => void;
  onCancel: () => void;
}

/**
 * It is not the temperature that was set for printing: whether to wait for
 * it, or to print all the same. The printer may then start with nobody next
 * to it, so what is to be seen to first is asked now.
 */
export function WarmthDialog(props: WarmthDialogProps) {
  return (
    <Dialog
      open={props.question !== null}
      onOpenChange={(open) => {
        if (!open) props.onCancel();
      }}
    >
      <DialogContent className="sm:max-w-md">
        <Question {...props} />
      </DialogContent>
    </Dialog>
  );
}

function Question({
  question,
  checked,
  onWait,
  onNow,
  onCancel,
}: WarmthDialogProps) {
  const { t, number } = useI18n();
  const { fromInternet } = useAccess();
  if (!question) return null;
  const warmth = question.temperature;
  const canWait = question.code === "too_cold" && !fromInternet;
  return (
    <>
      <DialogHeader>
        <DialogTitle>
          {warmth
            ? t("warmth.title", {
                degrees: `${number(warmth.degrees, 1)}\u00a0${warmth.unit}`,
              })
            : t("warmth.unknown")}
        </DialogTitle>
        <DialogDescription asChild className="grid gap-4 text-foreground">
          <div>
            <p className="text-base leading-relaxed">
              {t(`warmth.${question.code}`, {
                from: number(question.from, 0),
                to: number(question.to, 0),
              })}{" "}
              {canWait && t(question.heats ? "warmth.heats" : "warmth.waits")}
            </p>
            {canWait && !checked && (
              <p className="text-base font-medium leading-relaxed">
                {t("warmth.check")}
              </p>
            )}
          </div>
        </DialogDescription>
      </DialogHeader>
      <DialogFooter className="flex-wrap gap-2 sm:space-x-0">
        <Button type="button" variant="ghost" onClick={onCancel}>
          {t("common.cancel")}
        </Button>
        <Button type="button" variant="secondary" onClick={onNow}>
          {t("warmth.now")}
        </Button>
        {canWait && (
          <Button type="button" onClick={onWait}>
            {t(question.heats ? "warmth.heat" : "warmth.wait")}
          </Button>
        )}
      </DialogFooter>
    </>
  );
}
