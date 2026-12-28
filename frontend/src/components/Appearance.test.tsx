import { render } from "@testing-library/react";
import { expect, it } from "vitest";
import { Appearance } from "./Appearance";
import { LanguageProvider } from "@/lib/i18n";
import { themes } from "@/lib/themes";

it("shows what each theme looks like in a dot of its colours", () => {
  render(
    <LanguageProvider>
      <Appearance />
    </LanguageProvider>,
  );
  const dots = document.querySelectorAll("button span[style]");
  expect(dots).toHaveLength(themes.length);
  for (const [at, dot] of dots.entries()) {
    // Anything else than colours, and the browser leaves the dot empty.
    const { background } = (dot as HTMLElement).style;
    const colours = background.match(/rgb\([\d, ]+\)|#[0-9a-f]{3,6}\b/gi);
    expect(colours?.length, themes[at].id).toBeGreaterThan(1);
    expect(background, themes[at].id).not.toContain("object");
  }
});
