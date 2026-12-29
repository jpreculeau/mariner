import { describe, expect, it } from "vitest";
import type { LastPrint } from "@/lib/api";
import { layersOf, resinOf, weightOf } from "./prints";

// Without the kind of space each language puts in.
const plain = (text?: string | null) => text?.replace(/\s/g, " ");

describe("the figures of a print", () => {
  it("writes layers as the language writes long counts", () => {
    const print = {
      outcome: "stopped",
      layers_printed: 800,
      layer_count: 12140,
    } as LastPrint;
    expect(plain(layersOf(print, "fr"))).toBe("800 / 12 140");
    expect(layersOf(print, "en")).toBe("800 / 12,140");
    expect(layersOf({ ...print, outcome: "unknown" }, "en")).toBeUndefined();
  });

  it("writes a weight in kilograms from one on, as a volume in litres", () => {
    expect(plain(weightOf(2090, "fr"))).toBe("2,09 kg");
    expect(plain(weightOf(1000, "en"))).toBe("1 kg");
    expect(plain(weightOf(63.8, "fr"))).toBe("63,8 g");
    expect(plain(weightOf(999.96, "en"))).toBe("1 kg");
    expect(plain(weightOf(0.95, "en"))).toBe("1 g");
    expect(
      plain(resinOf({ resin_volume_ml: null, resin_weight_g: 2090 }, "en")),
    ).toBe("2.09 kg");
  });
});
