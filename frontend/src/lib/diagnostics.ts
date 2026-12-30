import { mapPrinterState, type Diagnostics } from "@/lib/api";
import { i18nFor, type I18n } from "@/lib/i18n";

/** What is needed to put the facts into words, in the page's language. */
export type Words = Pick<I18n, "t" | "fileSize" | "duration">;

type Printer = NonNullable<Diagnostics["printer"]>;
type Exchange = Diagnostics["exchanges"][number];
type Room = Diagnostics["room"]["files"];

/**
 * How old the state of the printer may be for Meepearl to ask its firmware
 * on the strength of it: `_FIRMWARE_STATUS_MAX_AGE_SECS` in
 * `printer_access.py`. The dashboard reads the state every 5 seconds, so
 * opening it and coming straight back is well within this.
 */
export const FIRMWARE_ASKED_WITHIN_SECS = 10;

const SHOWN_AS_ON_THE_DASHBOARD = new Set([
  "IDLE",
  "STARTING_PRINT",
  "PRINTING",
  "PAUSED",
  "CLOSED",
]);

export function portText(w: Words, printer: Printer): string {
  const values = {
    port:
      printer.port === "(other)" ? w.t("diagnostics.port.other") : printer.port,
    baud: printer.baudrate,
    error: printer.port_error ?? "",
  };
  switch (printer.port_state) {
    case "network":
      return w.t("diagnostics.port.network", {
        link: values.port.toUpperCase(),
      });
    case "open":
      return w.t("diagnostics.port.open", values);
    case "missing":
      return w.t("diagnostics.port.missing", values);
    case "failed":
      return w.t("diagnostics.port.failed", values);
    default:
      return w.t("diagnostics.port.notYet", values);
  }
}

export function voltageText(w: Words, underVoltage: boolean | null): string {
  if (underVoltage === null) return w.t("diagnostics.voltage.unknown");
  return w.t(
    underVoltage ? "diagnostics.voltage.low" : "diagnostics.voltage.ok",
  );
}

/**
 * The firmware, or what to do to have it. The printer is asked only when it
 * was seen ready a moment ago, and opening the dashboard sees to that: said
 * where nothing was seen, or too long ago; where a print is on, the printer
 * is off, or it was seen just now, there is nothing to do.
 */
export function firmwareText(w: Words, printer: Printer): string {
  if (printer.firmware !== null) return printer.firmware;
  const stale =
    printer.state === null ||
    (printer.state === "IDLE" &&
      printer.idle_confirmed &&
      (printer.state_age_secs ?? 0) >= FIRMWARE_ASKED_WITHIN_SECS);
  return w.t(stale ? "diagnostics.firmware.notAsked" : "diagnostics.notKnown");
}

/**
 * When the printer was last seen, and doing what: in the words of the
 * dashboard, or, for the report, those of the printer (*named*).
 */
export function seenText(w: Words, printer: Printer, named = false): string {
  if (printer.state === null || printer.state_age_secs === null) {
    return w.t("diagnostics.notKnown");
  }
  const age = printer.state_age_secs;
  const ago =
    age < 60
      ? w.t("diagnostics.ago.secs", { count: age })
      : w.t("diagnostics.ago.long", { time: w.duration(age) });
  // A name the dashboard has no word for stays as the printer wrote it:
  // `mapPrinterState` would read it as ready.
  const state =
    named || !SHOWN_AS_ON_THE_DASHBOARD.has(printer.state)
      ? printer.state
      : w.t(`status.${mapPrinterState(printer.state)}`);
  return `${state}, ${ago}`;
}

export function roomText(w: Words, room: Room): string {
  return room
    ? w.t("diagnostics.room.value", {
        free: w.fileSize(room.free_bytes),
        total: w.fileSize(room.total_bytes),
      })
    : w.t("diagnostics.notKnown");
}

/** What the printer said, or why it said nothing. */
export function answerText(w: Words, exchange: Exchange): string {
  if (exchange.outcome === "answered") return exchange.answer;
  if (exchange.outcome === "sent") return w.t("diagnostics.exchanges.sent");
  if (exchange.outcome.startsWith("port_error:")) {
    return w.t("diagnostics.exchanges.portError", {
      error: exchange.outcome.slice("port_error:".length),
    });
  }
  return w.t("diagnostics.exchanges.silent");
}

const when = (seconds: number) => new Date(seconds * 1000).toISOString();

/**
 * The report to attach to a request for help: always in English, so that
 * it can be read anywhere. Written from the fields listed here and no
 * others, whatever the answer holds.
 */
export function reportText(found: Diagnostics, now: Date): string {
  const w: Words = i18nFor("en", () => {});
  const { t } = w;
  const known = (value: string | null) => value ?? t("diagnostics.notKnown");
  const line = (label: string, value: string) => `${label}: ${value}`;
  const { meepearl, computer, printer, room } = found;
  const lines: string[] = [
    t("diagnostics.report.title"),
    line(t("diagnostics.report.made"), now.toISOString()),
    "",
    t("diagnostics.meepearl"),
    line(t("diagnostics.version"), known(meepearl?.version ?? null)),
    "",
    t("diagnostics.computer"),
    line(t("diagnostics.model"), known(computer?.model ?? null)),
    line(t("diagnostics.system"), known(computer?.system ?? null)),
    line(t("diagnostics.kernel"), known(computer?.kernel ?? null)),
    line(t("diagnostics.python"), known(computer?.python ?? null)),
    line(
      t("diagnostics.voltage"),
      voltageText(w, computer ? computer.under_voltage : null),
    ),
    "",
    t("diagnostics.printer"),
    line(
      t("diagnostics.port"),
      printer ? portText(w, printer) : t("diagnostics.notKnown"),
    ),
    line(
      t("diagnostics.seen"),
      printer ? seenText(w, printer, true) : t("diagnostics.notKnown"),
    ),
    line(t("diagnostics.firmware"), known(printer?.firmware ?? null)),
    "",
    t("diagnostics.room"),
    line(t("diagnostics.room.files"), roomText(w, room.files)),
    line(t("diagnostics.room.spool"), roomText(w, room.spool)),
    "",
    t("diagnostics.exchanges"),
    ...(found.exchanges.length === 0
      ? [t("diagnostics.none")]
      : found.exchanges.map((each) =>
          [
            when(each.at),
            each.command,
            answerText(w, each),
            t("diagnostics.ms", { ms: each.ms }),
          ].join("  "),
        )),
    "",
    t("diagnostics.problems"),
    ...(found.problems.length === 0
      ? [t("diagnostics.none")]
      : [
          t("diagnostics.problems.total", {
            count: found.problems_since_start,
          }),
          ...found.problems.map((each) =>
            [when(each.at), each.level, each.where, each.what, each.error]
              .filter(Boolean)
              .join("  "),
          ),
        ]),
    "",
  ];
  return lines.join("\n");
}

/** meepearl-report-20261224-0905.txt: the day and the minute, nothing else. */
export function reportFileName(now: Date): string {
  const two = (value: number) => String(value).padStart(2, "0");
  return (
    `meepearl-report-${now.getFullYear()}${two(now.getMonth() + 1)}${two(now.getDate())}` +
    `-${two(now.getHours())}${two(now.getMinutes())}.txt`
  );
}
