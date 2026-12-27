import { describe, expect, it } from "vitest";
import { extentOf } from "./extent";

/** A picture of 4 by 10, dark, with a point of *light* on these rows. */
const picture = (rows: number[], light = 200) => {
  const points = new Uint8ClampedArray(4 * 10 * 4).fill(10);
  for (const row of rows) points[(row * 4 + 2) * 4 + 1] = light;
  return points;
};

describe("where something is drawn", () => {
  it("goes from the first row to the last that are not the background", () => {
    expect(extentOf(picture([3, 6]), 4, 10)).toEqual({ top: 0.3, bottom: 0.7 });
    expect(extentOf(picture([9]), 4, 10)).toEqual({ top: 0.9, bottom: 1 });
  });

  it("is the whole picture when nothing stands out", () => {
    expect(extentOf(picture([]), 4, 10)).toEqual({ top: 0, bottom: 1 });
    expect(extentOf(picture([5], 30), 4, 10)).toEqual({ top: 0, bottom: 1 });
  });
});
