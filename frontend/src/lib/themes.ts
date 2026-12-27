import type { PrinterProfile } from "@/lib/api";
import { forget, remember, remembered } from "@/lib/storage";

/** "H S% L%", as the page's stylesheet writes its colours. */
type Colour = string;

export interface PrinterTheme {
  id: string;
  name: string;
  /** Its colour, light enough to be read as text on the dark page. */
  colour: Colour;
  /** What is written on it. */
  onColour: Colour;
  /** What says that all is well, where its colour would say otherwise. */
  success?: Colour;
}

export const themes: PrinterTheme[] = [
  {
    id: "cyan",
    name: "ChiTu Cyan",
    colour: "175 70% 45%",
    onColour: "220 20% 6%",
  },
  {
    id: "mars",
    name: "Elegoo Mars",
    colour: "0 80% 66%",
    onColour: "0 0% 7%",
    // In red, "Ready" would look like something wrong.
    success: "220 14% 90%",
  },
  {
    id: "saturn",
    name: "Elegoo Saturn",
    colour: "20 100% 55%",
    onColour: "20 60% 6%",
  },
  {
    id: "photon",
    name: "Anycubic Photon",
    colour: "142 71% 45%",
    onColour: "142 71% 6%",
  },
];

/** Every colour of the page that goes with the theme. */
export function coloursOf(theme: PrinterTheme): Record<string, Colour> {
  const { colour, onColour, success = colour } = theme;
  return {
    primary: colour,
    "primary-foreground": onColour,
    accent: colour,
    "accent-foreground": onColour,
    ring: colour,
    success,
    "sidebar-primary": colour,
    "sidebar-primary-foreground": onColour,
    "sidebar-ring": colour,
  };
}

const CHOSEN_KEY = "mariner-theme";
const OF_THE_PRINTER_KEY = "mariner-theme-printer";

// What a browser that keeps nothing would forget: it holds for this visit.
const unkept = new Map<string, string>();

function keep(key: string, id: string) {
  remember(key, id);
  if (remembered(key) === id) unkept.delete(key);
  else unkept.set(key, id);
}

const kept = (key: string) => known(unkept.get(key) ?? remembered(key));

const known = (id: string | null) => themes.find((theme) => theme.id === id);

/**
 * The theme in use: the one the reader chose, else the one of the printer.
 * What earlier versions kept without being asked ("default") is no choice.
 */
export function themeInUse(): PrinterTheme {
  return kept(CHOSEN_KEY) ?? kept(OF_THE_PRINTER_KEY) ?? themes[0];
}

/** The theme that goes with a printer, by the name of its model. */
export function themeOf(printer: PrinterProfile | null): PrinterTheme | null {
  if (!printer) return null;
  const brand = printer.brand.toLowerCase();
  const model = printer.model.toLowerCase();
  const is = (maker: string, family: string) =>
    brand === maker && model.startsWith(family);
  if (is("elegoo", "saturn")) return known("saturn")!;
  if (is("elegoo", "mars")) return known("mars")!;
  if (is("anycubic", "photon")) return known("photon")!;
  return null;
}

const followers = new Set<() => void>();

/** Have *follower* called when the theme changes; what stops it is returned. */
export function followTheme(follower: () => void): () => void {
  followers.add(follower);
  return () => followers.delete(follower);
}

export function applyTheme() {
  const theme = themeInUse();
  // On the document itself: dialogs and menus are drawn at its root,
  // outside the page's frame.
  const style = document.documentElement.style;
  for (const [name, colour] of Object.entries(coloursOf(theme))) {
    style.setProperty(`--${name}`, colour);
  }
  document
    .querySelector('link[rel="icon"]')
    ?.setAttribute("href", `/favicon-${theme.id}.svg`);
  followers.forEach((follower) => follower());
}

export function chooseTheme(id: string) {
  keep(CHOSEN_KEY, id);
  applyTheme();
}

/** The printer is this one: the page takes its colours, unless others were
 * chosen. Kept, for the page to open in them. */
export function themeForPrinter(printer: PrinterProfile | null) {
  const theme = themeOf(printer);
  if (theme) keep(OF_THE_PRINTER_KEY, theme.id);
  else {
    unkept.delete(OF_THE_PRINTER_KEY);
    forget(OF_THE_PRINTER_KEY);
  }
  applyTheme();
}
