import { remember, remembered } from "@/lib/storage";
import { applyTheme } from "@/lib/themes";

/** What the page is drawn on: "device" is what the device itself prefers. */
export const grounds = ["dark", "light", "device"] as const;
export type Ground = (typeof grounds)[number];

const GROUND_KEY = "meepearl-ground";
// For this visit, in a browser that keeps nothing.
let chosen: Ground | null = null;

const light = () =>
  typeof window.matchMedia === "function"
    ? window.matchMedia("(prefers-color-scheme: light)")
    : null;

/** The one chosen; dark until then. */
export function groundChosen(): Ground {
  const kept = chosen ?? remembered(GROUND_KEY);
  return grounds.find((one) => one === kept) ?? grounds[0];
}

export function isDark(): boolean {
  const ground = groundChosen();
  return ground === "device" ? !light()?.matches : ground === "dark";
}

/** On the document itself, for dialogs and menus, drawn at its root. The
 * colours of the theme go with it. */
export function applyGround() {
  document.documentElement.classList.toggle("dark", isDark());
  applyTheme();
}

export function chooseGround(ground: Ground) {
  chosen = ground;
  remember(GROUND_KEY, ground);
  applyGround();
}

/** Follow the device when it goes from day to night with the page open. */
export function followDevice() {
  light()?.addEventListener("change", applyGround);
}
