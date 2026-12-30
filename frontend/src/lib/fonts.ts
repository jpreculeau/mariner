import { remember, remembered } from "@/lib/storage";

/**
 * The typefaces the page can be read in. All are free (SIL Open Font
 * License) and served with the page: nothing is fetched from another site.
 */
export interface ReadingFont {
  id: string;
  name: string;
  body: string;
  display: string;
  mono: string;
}

const HYPERLEGIBLE =
  '"Atkinson Hyperlegible Next Variable", system-ui, sans-serif';
// Figures and file names: every character the same width, and 0 O, 1 l I
// drawn apart.
const MONO = '"Atkinson Hyperlegible Mono Variable", ui-monospace, monospace';
const OPENDYSLEXIC = `"OpenDyslexic", ${HYPERLEGIBLE}`;

export const fonts: ReadingFont[] = [
  {
    id: "outfit",
    name: "Outfit, Atkinson Hyperlegible",
    // Round letters for the titles and the large figures; what is read, in
    // letters drawn by the Braille Institute so that those that look alike
    // (b d p q, I l 1, O 0) cannot be taken for one another.
    body: HYPERLEGIBLE,
    display: `"Outfit Variable", ${HYPERLEGIBLE}`,
    mono: MONO,
  },
  {
    id: "hyperlegible",
    name: "Atkinson Hyperlegible",
    // The titles too.
    body: HYPERLEGIBLE,
    display: HYPERLEGIBLE,
    mono: MONO,
  },
  {
    id: "opendyslexic",
    name: "OpenDyslexic",
    // Heavy at the foot of each letter, which some dyslexic readers find
    // keeps letters from turning and swapping.
    body: OPENDYSLEXIC,
    display: OPENDYSLEXIC,
    mono: MONO,
  },
];

const FONT_KEY = "meepearl-typeface";
// Earlier versions wrote "hyperlegible" there without being asked: it is no
// choice. The other one was.
const EARLIER_KEY = "meepearl-font";

function fontOf(id: string | null): ReadingFont {
  return fonts.find((font) => font.id === id) || fonts[0];
}

export function getStoredFontId(): string {
  const earlier = remembered(EARLIER_KEY);
  return fontOf(
    remembered(FONT_KEY) ??
      (earlier === "hyperlegible" ? null : earlier) ??
      // The one in use, in a browser that keeps nothing.
      document.documentElement.dataset.font ??
      null,
  ).id;
}

export function applyFont(fontId: string) {
  const font = fontOf(fontId);
  const style = document.documentElement.style;
  style.setProperty("--font-body", font.body);
  style.setProperty("--font-display", font.display);
  style.setProperty("--font-mono", font.mono);
  document.documentElement.dataset.font = font.id;
}

export function chooseFont(fontId: string) {
  applyFont(fontId);
  remember(FONT_KEY, fontOf(fontId).id);
}
