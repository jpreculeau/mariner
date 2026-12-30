import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  applyGround,
  chooseGround,
  followDevice,
  groundChosen,
  isDark,
} from "./ground";
import { hslOf, themes } from "./themes";

const root = document.documentElement;
const ink = () => root.style.getPropertyValue("--signal-ink");

/** A device that prefers a light page, until told otherwise. */
function device(light: boolean) {
  const query = { matches: light, then: () => {} };
  vi.spyOn(window, "matchMedia").mockReturnValue({
    get matches() {
      return query.matches;
    },
    addEventListener: (_: string, act: () => void) => {
      query.then = act;
    },
  } as unknown as MediaQueryList);
  return {
    turns(to: boolean) {
      query.matches = to;
      query.then();
    },
  };
}

describe("what the page is drawn on", () => {
  beforeEach(() => {
    localStorage.clear();
    root.className = "dark";
    root.style.cssText = "";
  });

  afterEach(() => {
    vi.restoreAllMocks();
    chooseGround("dark");
  });

  it("is dark until another is chosen, whatever the device prefers", async () => {
    device(true);
    vi.resetModules();
    const fresh = await import("./ground");
    expect(fresh.groundChosen()).toBe("dark");
    fresh.applyGround();
    expect(root).toHaveClass("dark");
  });

  it("goes light at once, with the colours that can be read there", () => {
    chooseGround("light");
    expect(root).not.toHaveClass("dark");
    expect(ink()).toBe(hslOf(themes[0].ink.light));
    expect(localStorage.getItem("meepearl-ground")).toBe("light");
    chooseGround("dark");
    expect(root).toHaveClass("dark");
    expect(ink()).toBe(hslOf(themes[0].ink.dark));
  });

  it("follows the device where that is chosen, and only there", () => {
    const itself = device(true);
    followDevice();
    chooseGround("device");
    expect(isDark()).toBe(false);
    itself.turns(false);
    expect(root).toHaveClass("dark");
    chooseGround("dark");
    itself.turns(true);
    expect(root).toHaveClass("dark");
  });

  it("is right before the page itself has come", () => {
    const early = new Function(
      readFileSync(resolve(__dirname, "../../public/ground.js"), "utf-8"),
    );
    for (const prefersLight of [true, false]) {
      device(prefersLight);
      for (const chosen of [null, "dark", "light", "device", "pink"]) {
        localStorage.clear();
        if (chosen) localStorage.setItem("meepearl-ground", chosen);
        early();
        expect(root.classList.contains("dark"), `${chosen}`).toBe(
          !(chosen === "light" || (chosen === "device" && prefersLight)),
        );
      }
    }
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new DOMException("denied", "SecurityError");
    });
    early();
    expect(root).toHaveClass("dark");
    // Asked for in the head, without waiting for anything.
    const html = readFileSync(resolve(__dirname, "../../index.html"), "utf-8");
    expect(html.split("</head>")[0]).toContain(
      '<script src="/ground.js"></script>',
    );
  });

  it("first takes up what was kept under the name of Mariner", () => {
    const early = new Function(
      readFileSync(resolve(__dirname, "../../public/ground.js"), "utf-8"),
    );
    device(false);
    localStorage.setItem("mariner-ground", "light");
    localStorage.setItem("mariner.finishAt", "07:00");
    localStorage.setItem("mariner-theme", "photon");
    localStorage.setItem("meepearl-theme", "saturn");
    localStorage.setItem("marinersomething", "of another");
    early();
    early();
    expect(root).not.toHaveClass("dark");
    expect({ ...localStorage }).toEqual({
      "meepearl-ground": "light",
      "meepearl.finishAt": "07:00",
      "meepearl-theme": "saturn",
      marinersomething: "of another",
    });
  });

  it("is applied, and followed, as the page starts", () => {
    const main = readFileSync(resolve(__dirname, "../main.tsx"), "utf-8");
    const before = main.split("createRoot(")[0];
    expect(before).toMatch(/^applyGround\(\);$/m);
    expect(before).toMatch(/^followDevice\(\);$/m);
  });

  it("lasts for the visit in a browser that keeps nothing", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new DOMException("denied", "SecurityError");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new DOMException("denied", "SecurityError");
    });
    chooseGround("light");
    applyGround();
    expect(groundChosen()).toBe("light");
    expect(root).not.toHaveClass("dark");
  });
});
