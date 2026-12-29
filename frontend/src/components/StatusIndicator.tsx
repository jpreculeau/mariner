import { cn } from "@/lib/utils";
import type { PrinterStatus } from "@/lib/api";
import { useI18n, type TextKey } from "@/lib/i18n";

/** What the printer does, or how what it did has just ended, that the
 * print to come waits, or that the plate or a robot moves. */
type Shown =
  PrinterStatus | "completed" | "stopped" | "waiting" | "moving" | "robot";

const statusConfig: Record<
  Shown,
  { label: TextKey; dotClass: string; textClass: string }
> = {
  idle: {
    label: "status.idle",
    dotClass: "bg-success",
    textClass: "bg-secondary",
  },
  completed: {
    label: "status.completed",
    dotClass: "bg-success",
    textClass: "bg-secondary",
  },
  stopped: {
    label: "status.stopped",
    dotClass: "bg-warning",
    textClass: "bg-secondary",
  },
  waiting: {
    label: "status.waiting",
    dotClass: "bg-warning",
    textClass: "bg-secondary",
  },
  robot: {
    label: "status.robot",
    dotClass: "bg-warning",
    textClass: "bg-secondary",
  },
  moving: {
    label: "status.moving",
    dotClass: "bg-warning",
    textClass: "bg-secondary",
  },
  printing: {
    label: "status.printing",
    dotClass: "bg-signal-ink animate-pulse-glow",
    textClass: "bg-signal/[0.17] text-signal-ink",
  },
  paused: {
    label: "status.paused",
    dotClass: "bg-warning",
    textClass: "bg-secondary text-warning",
  },
  offline: {
    label: "status.offline",
    dotClass: "bg-danger",
    textClass: "bg-secondary text-danger",
  },
};

export function StatusIndicator({ status }: { status: Shown }) {
  const { t } = useI18n();
  const config = statusConfig[status];
  const label = t(config.label);

  return (
    // Announced when it changes: a print that pauses or a printer that
    // stops answering is not only something to see.
    <div
      role="status"
      aria-label={t("status.label", { status: label })}
      className={cn(
        "flex min-w-0 items-center gap-2 rounded-full border border-[color:var(--edge)] px-3.5 py-1.5",
        config.textClass,
      )}
    >
      <div
        className={cn("h-2 w-2 shrink-0 rounded-full", config.dotClass)}
        aria-hidden
      />
      <span className="text-sm font-semibold leading-tight">{label}</span>
    </div>
  );
}
