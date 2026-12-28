import type {
  AdhesionCheck,
  FilePrints,
  LastPrint,
  PrintedFile,
} from "@/lib/api";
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

/** Whether the reader is asked to go and look whether the print holds: nothing
 * else matters then. */
export const isToBeSeen = (check?: AdhesionCheck | null) =>
  check?.progress === "paused";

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

/** How many times it was printed, however that went. */
export const countOf = ({ prints }: PrintedFile) =>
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

/** A volume of resin: in litres from one on, and no decimal for nothing. */
export function volumeOf(millilitres: number, lang: Lang): string {
  const litres = millilitres >= 1000;
  const value = litres ? millilitres / 1000 : millilitres;
  const digits = litres ? 2 : 1;
  const whole = Number(value.toFixed(digits)) % 1 === 0;
  return `${formatNumber(lang, value, whole ? 0 : digits)}\u00a0${litres ? "l" : "ml"}`;
}

/** The resin a file takes, as it says it; null where it does not. */
export function resinOf(
  {
    resin_volume_ml: volume,
    resin_weight_g: weight,
  }: Pick<LastPrint, "resin_volume_ml" | "resin_weight_g">,
  lang: Lang,
): string | null {
  if (volume !== null) return volumeOf(volume, lang);
  if (weight !== null) return `${formatNumber(lang, weight, 1)}\u00a0g`;
  return null;
}
