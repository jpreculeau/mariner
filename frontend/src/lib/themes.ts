import type { PrinterProfile } from "@/lib/api";
import { forget, remember, remembered } from "@/lib/storage";

/** "#rrggbb". */
type Hex = string;

/** One for the dark page, one for the light. */
interface ByGround<What> {
  dark: What;
  light: What;
}

export interface PrinterTheme {
  id: string;
  /** What it is called: by its colour, or by the brand it goes with. */
  brand?: string;
  /** What fills a command: the main button, the page one is on, a filter. */
  colour: ByGround<Hex>;
  /** What is written on it. */
  on: ByGround<Hex>;
  /** What fills a switch that is on, or a gauge, where it is another. */
  signal?: ByGround<Hex>;
  /** To be read, and to draw an edge with. */
  ink: ByGround<Hex>;
  /** Its colour is hard to see on a dark page. */
  deep?: boolean;
  /** From the top of a printed object to its foot, where they are others. */
  piece?: ByGround<[Hex, Hex]>;
  /** Other colours of the page that go with it, by their name. */
  others?: ByGround<Record<string, Hex>>;
}

const DARK = "#14202b";
const WHITE = "#ffffff";
const both = (colour: Hex) => ({ dark: colour, light: colour });

// The first is what the stylesheet gives. Those named after a printer keep
// the name they had, which browsers hold.
export const themes: PrinterTheme[] = [
  {
    id: "pearl",
    colour: { dark: "#eadfee", light: "#3b4270" },
    on: { dark: DARK, light: WHITE },
    signal: { dark: "#b9cde4", light: "#7d86bd" },
    ink: { dark: "#d8cdea", light: "#3b4270" },
    piece: { dark: ["#f6e6ef", "#a9c3e2"], light: ["#b3a8dc", "#4a5a94"] },
  },
  {
    id: "cyan",
    colour: both("#1fc0b0"),
    on: both(DARK),
    ink: { dark: "#4fd8ca", light: "#07675e" },
  },
  {
    id: "saturn",
    colour: both("#ff7a1a"),
    on: both(DARK),
    ink: { dark: "#ff9a52", light: "#a84300" },
  },
  {
    id: "yellow",
    colour: both("#ffcf33"),
    on: both(DARK),
    ink: { dark: "#ffd95c", light: "#735600" },
    others: { dark: { warning: "#ff9d6b" }, light: { warning: "#a83c00" } },
  },
  {
    id: "mars",
    colour: both("#f4696b"),
    on: both(DARK),
    ink: { dark: "#ff9091", light: "#b3262c" },
    // In red, "Ready" would look like something wrong.
    others: { dark: { success: "#f3eff2" }, light: { success: DARK } },
  },
  {
    id: "photon",
    colour: both("#35c46a"),
    on: both(DARK),
    ink: { dark: "#5bdb8a", light: "#12692f" },
  },
  {
    // Its buttons go through all of them: see index.css.
    id: "rainbow",
    colour: both("#c79bf2"),
    on: both(DARK),
    ink: { dark: "#d8b6fa", light: "#6b2fa0" },
    others: { dark: { glow: "#3a2f4d" }, light: { glow: "#f0e3fb" } },
  },
  {
    // The colours of the flag of the bear community.
    id: "bear",
    colour: both("#e8963a"),
    on: both(DARK),
    ink: { dark: "#f5b768", light: "#87430a" },
    others: {
      dark: {
        background: "#1a120b",
        card: "#281c12",
        popover: "#352618",
        muted: "#1f150d",
        border: "#3d2c1d",
        input: "#9a8069",
        off: "#574230",
        "piece-left": "#8a7355",
        secondary: "#3b2a1b",
        accent: "#3b2a1b",
        "muted-foreground": "#c9b6a0",
        foreground: "#fbf1e3",
        glow: "#4a321c",
      },
      light: {
        background: "#f8f0e3",
        card: "#fffdf8",
        popover: "#fffdf8",
        muted: "#efe2cd",
        border: "#eadbc3",
        input: "#8a6f54",
        off: "#d8c5a8",
        secondary: "#efe2cd",
        accent: "#efe2cd",
        "muted-foreground": "#6a5138",
        foreground: "#2b1a0c",
        glow: "#fbe3bd",
      },
    },
  },
  {
    // For who sees little: black and white, thick edges, larger letters.
    id: "contrast",
    colour: { dark: "#ffe100", light: "#00309c" },
    on: { dark: "#000000", light: WHITE },
    ink: { dark: "#ffe100", light: "#00309c" },
    piece: { dark: ["#ffe100", "#ffe100"], light: ["#00309c", "#00309c"] },
    others: {
      dark: {
        ...plain("#000000", WHITE),
        off: "#6b6b6b",
        "piece-left": "#7c7c7c",
        warning: "#ffb000",
        danger: "#ffa3a3",
        destructive: "#ffa3a3",
        "destructive-foreground": "#000000",
      },
      light: {
        ...plain(WHITE, "#000000"),
        off: "#949494",
        "piece-left": "#898989",
        warning: "#8a3500",
        danger: "#a30000",
        destructive: "#a30000",
        "destructive-foreground": WHITE,
      },
    },
  },
  {
    id: "elegoo",
    brand: "Elegoo",
    deep: true,
    colour: both("#0035ff"),
    on: both(WHITE),
    signal: both("#35d0ff"),
    ink: { dark: "#8fb0ff", light: "#0035ff" },
  },
  {
    id: "anycubic",
    brand: "Anycubic",
    deep: true,
    colour: both("#005aff"),
    on: both(WHITE),
    signal: both("#7ba9ff"),
    ink: { dark: "#a3c3ff", light: "#0047c9" },
  },
  {
    id: "phrozen",
    brand: "Phrozen",
    colour: both("#d6964a"),
    on: both(DARK),
    signal: both("#6bbaef"),
    ink: { dark: "#8fccf4", light: "#7d4c10" },
  },
  {
    id: "prusa",
    brand: "Prusa",
    colour: both("#fa6831"),
    on: both(DARK),
    ink: { dark: "#ff9a72", light: "#a83a0c" },
  },
  {
    id: "formlabs",
    brand: "Formlabs",
    deep: true,
    colour: both("#085cff"),
    on: both(WHITE),
    signal: both("#ff5a00"),
    ink: { dark: "#ff9259", light: "#0648c9" },
  },
];

/** A page of two colours. */
function plain(ground: Hex, ink: Hex): Record<string, Hex> {
  const colours: Record<string, Hex> = {};
  for (const name of [
    "background",
    "card",
    "popover",
    "muted",
    "secondary",
    "accent",
    "glow",
  ]) {
    colours[name] = ground;
  }
  for (const name of ["foreground", "muted-foreground", "border", "input"]) {
    colours[name] = ink;
  }
  return colours;
}

/** "H S% L%", as the page's stylesheet writes its colours. */
export function hslOf(hex: Hex): string {
  const [red, green, blue] = [1, 3, 5].map(
    (at) => parseInt(hex.slice(at, at + 2), 16) / 255,
  );
  const most = Math.max(red, green, blue);
  const span = most - Math.min(red, green, blue);
  const light = most - span / 2;
  const hue = !span
    ? 0
    : most === red
      ? ((green - blue) / span + 6) % 6
      : most === green
        ? (blue - red) / span + 2
        : (red - green) / span + 4;
  const saturation = span ? span / (1 - Math.abs(2 * light - 1)) : 0;
  const short = (value: number) => Number(value.toFixed(1));
  return `${short(hue * 60)} ${short(saturation * 100)}% ${short(light * 100)}%`;
}

/** *hex* with that share of another colour in it. */
const mixed = (hex: Hex, other: Hex, share: number): Hex =>
  "#" +
  [1, 3, 5]
    .map((at) => [hex, other].map((of) => parseInt(of.slice(at, at + 2), 16)))
    .map(([one, two]) => Math.round(one + (two - one) * share))
    .map((part) => part.toString(16).padStart(2, "0"))
    .join("");

/** An object, from its top to its foot: in the colour of the buttons, lit from
 * above. On a dark page, more so where that colour is deep. */
function objectIn(
  { colour, ink, piece, deep }: PrinterTheme,
  ground: keyof ByGround<Hex>,
): [Hex, Hex] {
  if (piece) return piece[ground];
  const [other, top, foot] =
    ground === "light"
      ? ([ink.light, 0.28, 0.72] as const)
      : deep
        ? ([WHITE, 0.62, 0.32] as const)
        : ([WHITE, 0.42, 0] as const);
  return [
    mixed(colour[ground], other, top),
    mixed(colour[ground], other, foot),
  ];
}

/** Every colour of the page that goes with the theme. */
export function coloursOf(
  theme: PrinterTheme,
  ground: keyof ByGround<Hex>,
): Record<string, Hex> {
  const { colour, on, signal, ink, others } = theme;
  const [top, foot] = objectIn(theme, ground);
  const colours: Record<string, Hex> = {
    primary: colour[ground],
    "primary-foreground": on[ground],
    signal: (signal ?? colour)[ground],
    "signal-ink": ink[ground],
    ring: ink[ground],
    success: ink[ground],
    "piece-top": top,
    "piece-foot": foot,
    ...others?.[ground],
  };
  // What is written on a ground goes with it.
  if (colours.foreground) {
    for (const name of ["card", "popover", "secondary", "accent"]) {
      colours[`${name}-foreground`] = colours.foreground;
    }
  }
  return colours;
}

const CHOSEN_KEY = "meepearl-theme";
const OF_THE_PRINTER_KEY = "meepearl-theme-printer";

// What a browser that keeps nothing would forget: it holds for this visit.
const unkept = new Map<string, string>();

function keep(key: string, id: string) {
  remember(key, id);
  if (remembered(key) === id) unkept.delete(key);
  else unkept.set(key, id);
}

const kept = (key: string) => known(unkept.get(key) ?? remembered(key));

const known = (id: string | null) => themes.find((theme) => theme.id === id);

/** Whether the reader asked the device for more contrast. */
const contrastAsked = () =>
  typeof window.matchMedia === "function" &&
  window.matchMedia("(prefers-contrast: more)")?.matches === true;

/**
 * The theme in use: the one the reader chose, else the plainest for who asked
 * the device for more contrast, else the one of the printer. What earlier
 * versions kept without being asked ("default") is no choice.
 */
export function themeInUse(): PrinterTheme {
  return (
    kept(CHOSEN_KEY) ??
    (contrastAsked() ? known("contrast") : null) ??
    kept(OF_THE_PRINTER_KEY) ??
    themes[0]
  );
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
  // Those whose colours are the brand's, whatever the model.
  return (
    ["phrozen", "prusa", "formlabs"]
      .filter((maker) => brand.split(" ")[0] === maker)
      .map((maker) => known(maker)!)[0] ?? null
  );
}

const followers = new Set<() => void>();

/** Have *follower* called when the theme changes; what stops it is returned. */
export function followTheme(follower: () => void): () => void {
  followers.add(follower);
  return () => followers.delete(follower);
}

let drawn: string[] = [];

export function applyTheme() {
  const theme = themeInUse();
  // On the document itself: dialogs and menus are drawn at its root,
  // outside the page's frame.
  const { style, classList, dataset } = document.documentElement;
  const ground = classList.contains("dark") ? "dark" : "light";
  // Nothing is left of the one before.
  drawn.forEach((name) => style.removeProperty(`--${name}`));
  const colours = coloursOf(theme, ground);
  drawn = Object.keys(colours);
  drawn.forEach((name) => style.setProperty(`--${name}`, hslOf(colours[name])));
  // For what is more than a colour: see index.css.
  dataset.theme = theme.id;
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
