import { createContext, useContext } from "react";
import { remember, remembered } from "@/lib/storage";
import { en, type TextKey } from "./en";
import { fr } from "./fr";

export type { TextKey };
export type Lang = "en" | "fr";

/** The languages the page can be read in, each under its own name. */
export const languages: { id: Lang; name: string }[] = [
  { id: "en", name: "English" },
  { id: "fr", name: "Français" },
];

const texts: Record<Lang, Record<TextKey, string>> = { en, fr };
export const LANGUAGE_KEY = "meepearl-language";

function known(tag: string | null | undefined): Lang | null {
  const primary = (tag || "").toLowerCase().split("-")[0];
  return languages.find((language) => language.id === primary)?.id ?? null;
}

/**
 * The language to start in: the one the reader chose, else the first of
 * the browser's that the page has, else English.
 */
export function detectLanguage(): Lang {
  const chosen = known(remembered(LANGUAGE_KEY));
  if (chosen) return chosen;
  const spoken =
    typeof navigator !== "undefined" ? navigator.languages || [] : [];
  for (const tag of spoken) {
    const language = known(tag);
    if (language) return language;
  }
  return "en";
}

/** A text in a language, its `{blanks}` filled from `values`. */
export function translate(
  lang: Lang,
  key: TextKey,
  values: Record<string, string | number> = {},
): string {
  return texts[lang][key].replace(/\{(\w+)\}/g, (blank, name) =>
    name in values ? String(values[name]) : blank,
  );
}

/** A number as the language writes it, with so many decimals. */
export function formatNumber(lang: Lang, value: number, digits = 0): string {
  return new Intl.NumberFormat(lang, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
    useGrouping: false,
  }).format(value);
}

/** A count that may be long: "12,450" in English, "12 450" in French. */
export function formatCount(lang: Lang, value: number): string {
  return new Intl.NumberFormat(lang).format(value);
}

/** A percentage: "39.6%" in English, "39,6 %" in French. */
export function formatPercent(lang: Lang, value: number, digits = 0): string {
  const number = formatNumber(lang, value, digits);
  return lang === "fr" ? `${number}\u00a0%` : `${number}%`;
}

/**
 * A length of time, to the minute: "1h 33m" in English, "1 h 33 min" in
 * French, where "m" alone is read as metres.
 */
export function formatDuration(lang: Lang, seconds: number): string {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  if (lang === "fr") {
    const min = `${minutes}\u00a0min`;
    return hours > 0 ? `${hours}\u00a0h ${min}` : min;
  }
  return hours > 0 ? `${hours}h ${minutes}m` : `${minutes}m`;
}

/**
 * A size in bytes as the language writes it: "46.0 MB" in English,
 * "46,0 Mo" in French, where the units are octets.
 */
export function formatFileSize(lang: Lang, bytes: number): string {
  const units =
    lang === "fr" ? ["o", "Ko", "Mo", "Go"] : ["B", "KB", "MB", "GB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  // Whole bytes need no decimal.
  return `${formatNumber(lang, value, unit === 0 ? 0 : 1)}\u00a0${units[unit]}`;
}

/** A day (seconds since the epoch) as the language writes it. */
export function formatDate(lang: Lang, seconds: number): string {
  return new Intl.DateTimeFormat(lang, { dateStyle: "medium" }).format(
    new Date(seconds * 1000),
  );
}

/** A day and its time (seconds since the epoch): "27 déc. 2026, 14:32". */
export function formatMoment(lang: Lang, seconds: number): string {
  return new Intl.DateTimeFormat(lang, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(seconds * 1000));
}

/**
 * A moment (seconds since the epoch) as a time of day: "14:32". When it
 * does not fall on the same day as `now`, the day is added, so the time
 * cannot be read as today: "14:32, 27 Dec".
 */
export function formatClock(
  lang: Lang,
  seconds: number,
  now: Date = new Date(),
): string {
  const when = new Date(seconds * 1000);
  const time = new Intl.DateTimeFormat(lang, { timeStyle: "short" }).format(
    when,
  );
  const sameDay =
    when.getFullYear() === now.getFullYear() &&
    when.getMonth() === now.getMonth() &&
    when.getDate() === now.getDate();
  if (sameDay) return time;
  const day = new Intl.DateTimeFormat(lang, {
    day: "numeric",
    month: "short",
  }).format(when);
  return `${time}, ${day}`;
}

/**
 * An amount of money in a currency, as the language writes it: "1,80 €"
 * in French, "€1.80" in English. The currency is an ISO 4217 code.
 */
export function formatMoney(
  lang: Lang,
  value: number,
  currency: string,
): string {
  return new Intl.NumberFormat(lang, {
    style: "currency",
    currency,
  }).format(value);
}

export type Translate = (
  key: TextKey,
  values?: Record<string, string | number>,
) => string;

export interface I18n {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: Translate;
  /** Figures as the page's language writes them. */
  duration: (seconds: number) => string;
  percent: (value: number, digits?: number) => string;
  number: (value: number, digits?: number) => string;
  fileSize: (bytes: number) => string;
  date: (seconds: number) => string;
  /** A moment (seconds since the epoch) as a day and its time. */
  moment: (seconds: number) => string;
  /** A moment (seconds since the epoch) as a time of day. */
  clock: (seconds: number) => string;
  /** An amount in an ISO 4217 currency, as the language writes it. */
  money: (value: number, currency: string) => string;
}

/** What the page is given for a language. */
export function i18nFor(lang: Lang, setLang: (lang: Lang) => void): I18n {
  return {
    lang,
    setLang,
    t: (key, values) => translate(lang, key, values),
    duration: (seconds) => formatDuration(lang, seconds),
    percent: (value, digits) => formatPercent(lang, value, digits),
    number: (value, digits) => formatNumber(lang, value, digits),
    fileSize: (bytes) => formatFileSize(lang, bytes),
    date: (seconds) => formatDate(lang, seconds),
    moment: (seconds) => formatMoment(lang, seconds),
    clock: (seconds) => formatClock(lang, seconds),
    money: (value, currency) => formatMoney(lang, value, currency),
  };
}

// Where no language was set up (a component shown alone), English.
export const I18nContext = createContext<I18n>(i18nFor("en", () => {}));

export function useI18n(): I18n {
  return useContext(I18nContext);
}
