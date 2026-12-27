import { describe, it, expect } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { coloursOf, hslOf, themes, type PrinterTheme } from "./themes";

type Hsl = [number, number, number];

const css = readFileSync(resolve(__dirname, "../index.css"), "utf-8");
const PAGES = { dark: ".dark {", light: ":root {" } as const;
type Page = keyof typeof PAGES;

/** What the stylesheet says of one of the two pages. */
function blockOf(page: Page): string {
  const from = css.slice(css.indexOf(PAGES[page]));
  return from.slice(0, from.indexOf("\n  }"));
}

/** Its colours. */
function pageColours(page: Page): Record<string, Hsl> {
  const block = blockOf(page);
  const colours: Record<string, Hsl> = {};
  for (const [, name, h, s, l] of block.matchAll(
    /--([\w-]+):\s*([\d.]+)\s+([\d.]+)%\s+([\d.]+)%/g,
  )) {
    colours[name] = [Number(h), Number(s), Number(l)];
  }
  return colours;
}

const parse = (value: string): Hsl => {
  const [h, s, l] = value.replace(/%/g, "").split(/\s+/).map(Number);
  return [h, s, l];
};

type Rgb = { rgb: number[] };

/** Red, green and blue, from 0 to 1. */
function channels(colour: Hsl | Rgb): number[] {
  if ("rgb" in colour) return colour.rgb;
  const [h, s, l] = colour;
  const sat = s / 100;
  const light = l / 100;
  const a = sat * Math.min(light, 1 - light);
  return [0, 8, 4].map((n) => {
    const k = (n + h / 30) % 12;
    return light - a * Math.max(-1, Math.min(k - 3, 9 - k, 1));
  });
}

/** What is seen of a colour that lets another one through. */
function over(colour: Hsl, ground: Hsl, share: number): Rgb {
  const below = channels(ground);
  return {
    rgb: channels(colour).map((c, i) => c * share + below[i] * (1 - share)),
  };
}

function luminance(colour: Hsl | Rgb): number {
  const [red, green, blue] = channels(colour).map((value) =>
    value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4,
  );
  return 0.2126 * red + 0.7152 * green + 0.0722 * blue;
}

/** How far apart two colours are, as WCAG measures it: 1 to 21. */
function contrast(one: Hsl | Rgb, other: Hsl | Rgb): number {
  const [light, dark] = [luminance(one), luminance(other)].sort(
    (a, b) => b - a,
  );
  return (light + 0.05) / (dark + 0.05);
}

describe("colours", () => {
  it("measures as the standard does", () => {
    expect(contrast([0, 0, 100], [0, 0, 0])).toBeCloseTo(21, 1);
    expect(contrast([0, 0, 50], [0, 0, 50])).toBe(1);
  });
});

/** All the colours of the page in a theme. */
function drawnIn(theme: PrinterTheme, page: Page): Record<string, Hsl> {
  const own = Object.entries(coloursOf(theme, page)).map(
    ([name, colour]) => [name, parse(hslOf(colour))] as const,
  );
  return { ...pageColours(page), ...Object.fromEntries(own) };
}

const PAGE_OF_EACH = (["dark", "light"] as const).flatMap((page) =>
  themes.map((theme) => [theme.id, page, theme] as const),
);

describe("the two pages", () => {
  it("say the same colours", () => {
    const names = (of: Page) => Object.keys(pageColours(of)).sort();
    expect(names("dark")).toEqual(names("light"));
  });
});

describe.each(PAGE_OF_EACH)(
  "the theme %s on the %s page",
  (id, page, theme) => {
    const c = drawnIn(theme, page);
    // For who sees little, as far apart as the strictest level asks.
    const [read, seen] = id === "contrast" ? [7, 3] : [4.5, 3];
    // `secondary` is the button that is not the main one, and what is chosen
    // in a list; `glow`, the lit corner of a large card.
    const grounds = ["background", "card", "muted", "secondary", "glow"];

    it.each(["foreground", "muted-foreground", "danger", "warning"])(
      "sets text in %s apart from every ground it is read on",
      (text) => {
        for (const ground of grounds) {
          expect(
            contrast(c[text], c[ground]),
            `${text} on ${ground}`,
          ).toBeGreaterThanOrEqual(read);
        }
      },
    );

    it("sets the words of a filled button apart from what fills it", () => {
      for (const button of ["primary", "secondary", "destructive"]) {
        expect(
          contrast(c[`${button}-foreground`], c[button]),
          button,
        ).toBeGreaterThanOrEqual(read);
      }
    });

    it("draws the edge of a field or of a gauge where it can be seen", () => {
      for (const ground of ["background", "card"]) {
        expect(
          contrast(c.input, c[ground]),
          `edge on ${ground}`,
        ).toBeGreaterThanOrEqual(seen);
      }
    });

    it("keeps its signals readable", () => {
      // As text and icons on the page's grounds, and round what has focus.
      for (const ground of grounds) {
        for (const name of ["signal-ink", "ring", "success"]) {
          expect(
            contrast(c[name], c[ground]),
            `${name} on ${ground}`,
          ).toBeGreaterThanOrEqual(read);
        }
      }
      // The edge of what is on, on what is not.
      expect(contrast(c["signal-ink"], c.off)).toBeGreaterThanOrEqual(seen);
      // The word "Printing", on 17% of the colour over a card.
      expect(
        contrast(c["signal-ink"], over(c.signal, c.card, 0.17)),
      ).toBeGreaterThanOrEqual(4.5);
    });

    it("is told from what warns", () => {
      if (page === "light") return;
      // Which is always said in words too.
      expect(Math.abs(c.primary[0] - c.warning[0])).toBeGreaterThan(10);
    });
  },
);

describe("a theme", () => {
  it("starts as the stylesheet has it", () => {
    for (const page of ["dark", "light"] as const) {
      expect(drawnIn(themes[0], page)).toEqual(pageColours(page));
    }
  });

  it("has its words read on every colour of the rainbow", () => {
    const [, gradient] = /"rainbow"\] \.bg-primary \{([^}]*)\}/.exec(css)!;
    const stops = gradient.match(/#[0-9a-f]{6}/g)!;
    expect(stops).toHaveLength(6);
    const rainbow = themes.find(({ id }) => id === "rainbow")!;
    for (const stop of stops) {
      expect(
        contrast(parse(hslOf(rainbow.on.dark)), parse(hslOf(stop))),
        stop,
      ).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("has an icon of its colour", () => {
    for (const { id } of themes) {
      const icon = readFileSync(
        resolve(__dirname, `../../public/favicon-${id}.svg`),
        "utf-8",
      );
      expect(icon.includes("#45e6c8"), id).toBe(id === "cyan");
    }
  });
});

describe("the page, before anything was chosen", () => {
  it("is dark, dialogs and menus included", () => {
    // Those are drawn outside the page's frame, at the root of the
    // document: set on the frame alone, the dark colours left them light.
    const html = readFileSync(resolve(__dirname, "../../index.html"), "utf-8");
    expect(html).toMatch(/<html[^>]*\bclass="dark"/);
  });
});

/** What the stylesheet says for a selector, outside its layers. */
function ruleOf(selector: string): string {
  const at = css.indexOf(`\n${selector} {`);
  expect(at, selector).toBeGreaterThan(-1);
  return css.slice(at, css.indexOf("}", at));
}

describe("what the stylesheet does not leave to the colours", () => {
  it("gives what is chosen an edge, and a line where the system has the colours", () => {
    const chosen = ':is([aria-current="page"], [aria-pressed="true"])';
    // `signal-ink` is told from every ground: see above.
    expect(ruleOf(chosen)).toContain("border-color: hsl(var(--signal-ink))");
    const forced = css.slice(css.indexOf("everything has an edge"));
    expect(forced.slice(0, forced.indexOf("}"))).toMatch(
      /forced-colors: active[^]*aria-pressed[^]*text-decoration: underline/,
    );
  });

  it("sets what an empty field suggests in the colour of a text", () => {
    // More precise than the reset, which has a grey of its own.
    expect(ruleOf("input::placeholder,\ntextarea::placeholder")).toContain(
      "color: hsl(var(--muted-foreground))",
    );
  });

  it("is larger, thicker and plainer for who sees little", () => {
    const own = '[data-theme="contrast"]';
    expect(ruleOf(own)).toMatch(/--edge: hsl[^]*font-size: 114%/);
    expect(ruleOf(`${own} .border`)).toContain("border-width: 2px");
    expect(
      ruleOf(`${own} :is([aria-current="page"], [aria-pressed="true"])`),
    ).toContain("text-decoration: underline");
    expect(ruleOf(`${own} .card-lit`)).toContain("background-image: none");
    expect(ruleOf(`${own} :is(.shadow-lg, .shadow-md)`)).toContain(
      "box-shadow: none",
    );
  });

  it("keeps what has focus from under the two bars", () => {
    expect(css).toMatch(/scroll-padding-top: 5rem/);
    // Two lines of it, where the menu is in it.
    expect(css).toMatch(
      /min-width: 1024px\) \{\s*html \{[^}]*scroll-padding-top: 9rem/,
    );
    // As wide as the menu is at the bottom, `lg` in AppNav, where messages
    // are not over it.
    const source = (path: string) =>
      readFileSync(resolve(__dirname, "../components", path), "utf-8");
    expect(source("ui/sonner.tsx")).toContain('"(max-width: 1023px)"');
    expect(source("AppNav.tsx")).toMatch(/"fixed inset-x[^"]* lg:static /);
    expect(css).toMatch(
      /max-width: 1023px\) \{\s*html \{[^}]*scroll-padding-bottom: 7rem/,
    );
  });
});

describe("movement", () => {
  it("stops what moves without end for a reader who asked for stillness", () => {
    const still = css.slice(css.indexOf("prefers-reduced-motion: reduce"));
    expect(still).toMatch(/animation-iteration-count:\s*1\s*!important/);
    expect(still).toMatch(/animation-duration:\s*0\.01ms\s*!important/);
  });
});
