import { useState, type SyntheticEvent } from "react";
import { lookAt, type Looked } from "@/lib/extent";

// What was made of each picture, for the visit: its address changes with its
// file. The first to come leaves first.
const kept = new Map<string, Looked>();
const MOST = 200;

/** The version is not known: another file may come under this address. */
const unsure = (url: string) => /[?&]v=0(&|$)/.test(url);

/**
 * The object of a picture, without the ground its slicer gave it, which would
 * be a dark square on the page. Made once, by the browser: nothing is asked
 * of the computer beside the printer.
 */
export function useCutOut(url: string) {
  const [seen, setSeen] = useState<(Looked & { url: string }) | null>(null);
  const looked = kept.get(url) ?? (seen?.url === url ? seen : null);
  return {
    looked,
    onLoad: (event: SyntheticEvent<HTMLImageElement>) => {
      if (looked) return;
      const made = lookAt(event.currentTarget);
      if (!unsure(url)) {
        kept.set(url, made);
        if (kept.size > MOST) kept.delete(kept.keys().next().value!);
      }
      setSeen({ url, ...made });
    },
  };
}
