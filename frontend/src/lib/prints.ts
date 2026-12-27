import type { FilePrints, LastPrint, PrintedFile } from "@/lib/api";
import type { Lang, TextKey } from "@/lib/i18n";
import { formatNumber } from "@/lib/i18n/core";

/** Under what the print that waits is kept. */
export const WAITING = ["waiting"];

/** Goes stale with the lists of files, and is not the name of a folder. */
export const PRINTED_FILES = ["files", { printed: true }];

/** The same. */
export const RECEIVED_FILE = ["files", { received: true }];

/** For how long the last print is what the dashboard shows first. */
const JUST_ENDED_SECS = 12 * 3600;

export const hasJustEnded = (print: LastPrint): boolean =>
  Date.now() / 1000 - print.end_time < JUST_ENDED_SECS;

const OUTCOMES = ["completed", "stopped", "unknown"] as const;

/** "Completed: 3 · Stopped: 1", without those there are none of. */
export function outcomesOf(
  prints: Pick<FilePrints, (typeof OUTCOMES)[number]>,
  t: (key: TextKey, values: { count: number }) => string,
): string {
  return OUTCOMES.filter((outcome) => prints[outcome] > 0)
    .map((outcome) => t(`history.count.${outcome}`, { count: prints[outcome] }))
    .join(" · ");
}

const countOf = ({ prints }: PrintedFile) =>
  prints.completed + prints.stopped + prints.unknown;

/** Those printed more than once, most often first, then the last printed. */
export function mostPrinted(files: PrintedFile[]): PrintedFile[] {
  return files
    .filter((file) => countOf(file) > 1)
    .sort((a, b) => countOf(b) - countOf(a));
}

/**
 * The layers printed, over those of the file. The layers last seen say
 * nothing of a print that went on unwatched.
 */
export function layersOf(print: LastPrint): string | undefined {
  if (print.outcome === "unknown") return undefined;
  return `${print.layers_printed} / ${print.layer_count}`;
}

/** The resin a file takes, as it says it; null where it does not. */
export function resinOf(
  {
    resin_volume_ml: volume,
    resin_weight_g: weight,
  }: Pick<LastPrint, "resin_volume_ml" | "resin_weight_g">,
  lang: Lang,
): string | null {
  if (volume !== null) return `${formatNumber(lang, volume, 1)}\u00a0ml`;
  if (weight !== null) return `${formatNumber(lang, weight, 1)}\u00a0g`;
  return null;
}
