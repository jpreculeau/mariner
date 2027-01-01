import type {
  AdhesionCheck,
  FilePrints,
  LastPrint,
  PrintedFile,
} from "@/lib/api";
import type { Lang, TextKey } from "@/lib/i18n";
import { formatCount, formatNumber } from "@/lib/i18n/core";

/** Under what the print that waits is kept. */
export const WAITING = ["waiting"];

/** Goes stale with the lists of files, and is not the name of a folder. */
export const PRINTED_FILES = ["files", { printed: true }];

/** The same. */
export const RECEIVED_FILE = ["files", { received: true }];

/** The same. */
export const TIDYING = ["files", { tidying: true }];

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
export function layersOf(print: LastPrint, lang: Lang): string | undefined {
  if (print.outcome === "unknown") return undefined;
  return `${formatCount(lang, print.layers_printed)} / ${formatCount(lang, print.layer_count)}`;
}

/** In the larger unit from one on, and no decimal for nothing. */
function amountOf(value: number, lang: Lang, small: string, large: string) {
  const tenths = Math.round(value * 10) / 10;
  const much = tenths >= 1000;
  const shown = much ? Math.round(value / 10) / 100 : tenths;
  const digits = shown % 1 === 0 ? 0 : much ? 2 : 1;
  return `${formatNumber(lang, shown, digits)}\u00a0${much ? large : small}`;
}

/** A volume of resin: in litres from one on. */
export const volumeOf = (millilitres: number, lang: Lang): string =>
  amountOf(millilitres, lang, "ml", "l");

/** A weight of resin: in kilograms from one on. */
export const weightOf = (grams: number, lang: Lang): string =>
  amountOf(grams, lang, "g", "kg");

/** The resin a file takes, as it says it; null where it does not. */
export function resinOf(
  {
    resin_volume_ml: volume,
    resin_weight_g: weight,
  }: Pick<LastPrint, "resin_volume_ml" | "resin_weight_g">,
  lang: Lang,
): string | null {
  if (volume !== null) return volumeOf(volume, lang);
  if (weight !== null) return weightOf(weight, lang);
  return null;
}
