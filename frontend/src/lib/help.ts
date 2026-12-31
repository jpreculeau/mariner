import { ApiError } from "@/lib/api";
import { en } from "@/lib/i18n/en";

/**
 * Where something is told in the guide that Meepearl carries with it: a page
 * of the documentation, and a place in it. The places are the same in every
 * language: labels written in the pages (`.. _help-files:`), and for what
 * goes wrong the code of the error (see docs/_guide/guide.py). That each of
 * them is there, in both languages, is held by mariner/tests/test_help.py.
 */
export type HelpAt = string;

const WELL_FORMED = /^([a-z][a-z-]*)(?:\.([\w-]+))?$/;

export function helpPlace(at: string): { page: string; id?: string } | null {
  const found = WELL_FORMED.exec(at);
  return found && { page: found[1], id: found[2] };
}

/** What to read about a failure: its own line in the table of the errors. */
export function helpForError(error: unknown): HelpAt {
  const code = error instanceof ApiError ? error.code : undefined;
  if (code && `error.${code}` in en) return `errors.error-${code}`;
  // What a browser throws when nothing answered.
  if (error instanceof TypeError) return "errors.error-network";
  return "errors.error-unknown";
}

/** What there is to read about each tab of the settings. */
const TABS: Record<string, HelpAt[]> = {
  upkeep: ["screens.help-settings-upkeep"],
  printer: [
    "screens.help-settings-printer",
    "screens.help-settings-prints",
    "supported-printers",
  ],
  equipment: [
    "screens.help-settings-home-assistant",
    "home-assistant",
    "screens.help-settings-homekit",
    "homekit",
    "screens.help-settings-apps",
    "mobile-apps",
    "screens.help-settings-mqtt",
    "mqtt",
    "screens.help-settings-robots",
    "robots",
    "screens.help-settings-cameras",
    "cameras",
  ],
  resins: ["screens.help-settings-resins"],
  files: [
    "screens.help-settings-files",
    "screens.help-settings-slicers",
    "network-printing",
    "network-folder",
  ],
  access: [
    "screens.help-settings-password",
    "screens.help-settings-keys",
    "screens.help-settings-code",
    "screens.help-settings-sign-ins",
    "password-and-settings",
    "internet",
  ],
  appearance: ["screens.help-settings-appearance"],
  computer: [
    "screens.help-settings-version",
    "screens.help-settings-computer",
    "screens.help-settings-backup",
    "screens.help-settings-diagnostics",
    "upgrading-and-uninstalling",
  ],
};

/** What there is to read about the screen at an address. */
export function helpHere(pathname: string): HelpAt[] {
  const [, screen, tab] = pathname.split("/");
  if (screen === "files" && tab === "test-pieces") {
    return ["screens.help-test-pieces"];
  }
  if (screen === "files") {
    return [
      "screens.help-files",
      "screens.help-file",
      "troubleshooting.help-not-printable",
    ];
  }
  if (screen === "history") return ["screens.help-history"];
  if (screen === "settings") {
    // An address can say anything, "constructor" as well.
    const known = Object.prototype.hasOwnProperty.call(TABS, tab);
    return known ? TABS[tab] : TABS.upkeep;
  }
  return [
    "screens.help-home",
    "screens.help-before-print",
    "screens.help-finish-at",
    "screens.help-holds",
    "screens.help-stop",
    "first-visit-and-first-print.help-printer-answers",
  ];
}

const PARAMETER = "help";

/** What is read in the help, as the address says; null when it is closed. */
export function helpIn(search: string): HelpAt | null {
  return new URLSearchParams(search).get(PARAMETER);
}

function addressWith(at: HelpAt | null): string {
  const url = new URL(window.location.href);
  if (at) url.searchParams.set(PARAMETER, at);
  else url.searchParams.delete(PARAMETER);
  return url.pathname + url.search + url.hash;
}

const depth = (): number => window.history.state?.help ?? 0;

/** The router follows the address when it is told that it has changed. */
const tellTheRouter = () => window.dispatchEvent(new PopStateEvent("popstate"));

/**
 * Open the help, or go on to another place of it. It is laid over the page,
 * which stays as it was, with what was being typed; the browser's own
 * "back" goes back through what was read, then to the page.
 */
export function openHelp(at: HelpAt) {
  window.history.pushState(
    { ...window.history.state, help: depth() + 1 },
    "",
    addressWith(at),
  );
  tellTheRouter();
}

/** Back to the page, however much was read meanwhile. */
export function closeHelp() {
  // The address itself can have led to the help.
  const leave = () => {
    if (helpIn(window.location.search) === null) return;
    window.history.replaceState(window.history.state, "", addressWith(null));
    tellTheRouter();
  };
  if (depth() === 0) {
    leave();
    return;
  }
  window.addEventListener("popstate", leave, { once: true });
  window.history.go(-depth());
}
