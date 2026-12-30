import { beforeEach, describe, expect, it, vi } from "vitest";
import type { PrinterProfile } from "@/lib/api";
import {
  chooseTheme,
  followTheme,
  themeForPrinter,
  themeInUse,
  themeOf,
} from "./themes";

const printer = (brand: string, model: string): PrinterProfile => ({
  brand,
  model,
  resolution: "1x1",
  xyz_size: "1x1x1",
});
const shown = (name: string) =>
  document.documentElement.style.getPropertyValue(`--${name}`);

describe("the theme", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
    themeForPrinter(null);
  });

  it("goes with the printer, by its family", () => {
    for (const [brand, model, id] of [
      ["ELEGOO", "Saturn 4 Ultra", "saturn"],
      ["Elegoo", "mars 3", "mars"],
      ["Anycubic", "Photon Mono", "photon"],
      ["Phrozen", "Sonic Mini 4K", "phrozen"],
      ["Prusa Research", "SL1S Speed", "prusa"],
      ["Formlabs", "Form 4", "formlabs"],
      ["Prusament", "One", undefined],
      // Another family of a maker that has them.
      ["ELEGOO", "Jupiter", undefined],
      ["Creality", "Halot One", undefined],
      ["Maker", "Saturn", undefined],
    ] as const) {
      expect(themeOf(printer(brand, model))?.id, model).toBe(id);
    }
    expect(themeOf(null)).toBeNull();
  });

  it("changes every colour that goes with it, and the icon", () => {
    const icon = document.createElement("link");
    icon.rel = "icon";
    document.head.append(icon);
    const told = vi.fn();
    const stop = followTheme(told);
    themeForPrinter(printer("ELEGOO", "Saturn S"));
    expect(shown("primary")).toBe("25.2 100% 55.1%");
    expect(shown("success")).toBe(shown("signal-ink"));
    // An object goes from the colour of the buttons to that of the text.
    const light = (name: string) => Number(shown(name).match(/(\S+)%$/)![1]);
    expect(light("primary")).toBeGreaterThan(light("piece-top"));
    expect(light("piece-top")).toBeGreaterThan(light("piece-foot"));
    expect(light("piece-foot")).toBeGreaterThan(light("signal-ink"));
    expect(document.documentElement.dataset.theme).toBe("saturn");
    expect(icon.getAttribute("href")).toBe("/favicon-saturn.svg");
    expect(told).toHaveBeenCalledTimes(1);
    stop();
    themeForPrinter(printer("ELEGOO", "Mars 3"));
    // In red, "Ready" would look like something wrong.
    expect(shown("success")).not.toBe(shown("signal-ink"));
    themeForPrinter(null);
    expect(themeInUse().id).toBe("pearl");
    expect(told).toHaveBeenCalledTimes(1);
    icon.remove();
  });

  it("leaves nothing behind of the one before", () => {
    chooseTheme("bear");
    expect(shown("card")).not.toBe("");
    chooseTheme("saturn");
    for (const name of ["card", "foreground", "warning", "glow"]) {
      expect(shown(name), name).toBe("");
    }
  });

  it("is the plainest for who asked the device for more contrast", () => {
    vi.spyOn(window, "matchMedia").mockImplementation(
      (query) =>
        ({
          matches: query.includes("prefers-contrast: more"),
        }) as MediaQueryList,
    );
    themeForPrinter(printer("ELEGOO", "Saturn S"));
    expect(themeInUse().id).toBe("contrast");
    // Until they choose.
    chooseTheme("saturn");
    expect(themeInUse().id).toBe("saturn");
  });

  it("takes no choice from what was kept without being asked", () => {
    localStorage.setItem("meepearl-theme", "default");
    themeForPrinter(printer("ELEGOO", "Saturn S"));
    expect(themeInUse().id).toBe("saturn");
    localStorage.setItem("meepearl-theme", "photon");
    expect(themeInUse().id).toBe("photon");
  });

  it("holds for the visit where the browser keeps nothing", () => {
    vi.spyOn(Storage.prototype, "getItem").mockReturnValue(null);
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("full");
    });
    chooseTheme("photon");
    expect(themeInUse().id).toBe("photon");
    vi.restoreAllMocks();
    chooseTheme("cyan");
    expect(themeInUse().id).toBe("cyan");
  });
});
