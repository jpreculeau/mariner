import { remember, remembered } from "@/lib/storage";

const CHOSEN = "meepearl.finishAt";
const AT_FIRST = "08:00";

const isTime = (text: string | null): text is string =>
  text !== null && /^([01]\d|2[0-3]):[0-5]\d$/.test(text);

/** The time a print was last wanted to be over by, as "hh:mm". */
export function lastFinish(): string {
  const kept = remembered(CHOSEN);
  return isTime(kept) ? kept : AT_FIRST;
}

export function keepFinish(time: string): void {
  if (isTime(time)) remember(CHOSEN, time);
}

/**
 * The first time a print that lasts so long can be over at *time* ("hh:mm", by
 * the clock of the reader), in milliseconds since 1970; null if *time* is not
 * one.
 */
export function finishAt(
  time: string,
  lastsSecs: number,
  now: number,
): number | null {
  if (!isTime(time)) return null;
  const [hours, minutes] = time.split(":").map(Number);
  const soonest = now + lastsSecs * 1000;
  const end = new Date(soonest);
  end.setHours(hours, minutes, 0, 0);
  // By the calendar: a day is not always 24 hours.
  if (end.getTime() < soonest) end.setDate(end.getDate() + 1);
  return end.getTime();
}
