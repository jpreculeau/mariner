import type { LastPrint } from "@/lib/api";

/**
 * The layers printed, over those of the file. The layers last seen say
 * nothing of a print that went on unwatched.
 */
export function layersOf(print: LastPrint): string | undefined {
  if (print.outcome === "unknown") return undefined;
  return `${print.layers_printed} / ${print.layer_count}`;
}
