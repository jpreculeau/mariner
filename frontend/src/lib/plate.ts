import type { PlateWork } from "@/lib/api";
import { remember, remembered } from "@/lib/storage";

/** For how long the plate can be asked to move. */
export const MINUTES = [1, 2, 3, 5, 10, 15, 30];

/** What stirring takes besides its minutes, by the server's own reckoning. */
export const STIR_BESIDES_SECS = 90;

const AT_FIRST: Record<PlateWork, number> = { stir: 5, drip: 10 };

const minutesKey = (what: PlateWork) => `meepearl.plate.${what}.minutes`;
const hiddenKey = (what: PlateWork) => `meepearl.plate.${what}.warned`;

/** For how long it was last asked to. */
export function lastMinutes(what: PlateWork): number {
  const kept = Number(remembered(minutesKey(what)));
  return MINUTES.includes(kept) ? kept : AT_FIRST[what];
}

export function keepMinutes(what: PlateWork, minutes: number): void {
  remember(minutesKey(what), String(minutes));
}

const HEAT = "meepearl.plate.heat";

/** Whether the heater is to be on while a print drips, unless said otherwise. */
export const isHeatWanted = (): boolean => remembered(HEAT) !== "no";

export function keepHeat(wanted: boolean): void {
  remember(HEAT, wanted ? "yes" : "no");
}

/** Whether the reader asked not to be told again what it is like. */
export const isWarningHidden = (what: PlateWork): boolean =>
  remembered(hiddenKey(what)) === "hidden";

export function hideWarning(what: PlateWork): void {
  remember(hiddenKey(what), "hidden");
}
