import { describe, expect, it } from "vitest";
import { boxOf, clearGround, extentOf, shadeOnly } from "./extent";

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

/** A picture of rows of letters: "." is its ground, "a" and "b" are drawn,
 * the second darker. */
const drawn = (...rows: string[]) => {
  const points = new Uint8ClampedArray(rows.join("").length * 4);
  [...rows.join("")].forEach((letter, at) => {
    const light = { ".": 10, a: 200, b: 100 }[letter]!;
    points.set([light, light, light, 255], at * 4);
  });
  return { points, width: rows[0].length, height: rows.length };
};
/** Which points are left, row by row. */
const left = ({ points, width, height }: ReturnType<typeof drawn>) =>
  Array.from({ length: height }, (_, y) =>
    Array.from({ length: width }, (_, x) =>
      points[(y * width + x) * 4 + 3] ? "#" : ".",
    ).join(""),
  );
const cleared = (picture: ReturnType<typeof drawn>) =>
  clearGround(picture.points, picture.width, picture.height);

describe("an object without its ground", () => {
  it("keeps what is of that colour within it", () => {
    const ring = drawn(".....", ".aaa.", ".a.a.", ".aaa.", ".....");
    expect(cleared(ring)).toBe(true);
    expect(left(ring)).toEqual([".....", ".###.", ".###.", ".###.", "....."]);
    expect(boxOf(ring.points, 5, 5)).toEqual({
      left: 1,
      top: 1,
      width: 3,
      height: 3,
    });
  });

  it("goes round what is in its way", () => {
    const hook = drawn(
      "......",
      ".aaaa.",
      ".a..a.",
      ".a.aa.",
      ".a....",
      "......",
    );
    cleared(hook);
    expect(left(hook)[2]).toBe(".#..#.");
  });

  it("is left alone where the corners are not of one colour", () => {
    const full = drawn("a...", ".aa.", "....");
    expect(cleared(full)).toBe(false);
    expect(left(full)).toEqual(["####", "####", "####"]);
  });

  it("has nothing to lose where the picture lets the page through", () => {
    const clear = drawn("...", ".a.", "...");
    clear.points.forEach((_, at) => {
      if (at % 4 === 3 && at !== 19) clear.points[at] = 0;
    });
    expect(cleared(clear)).toBe(true);
    expect(left(clear)).toEqual(["...", ".#.", "..."]);
  });

  it("is nothing where all is ground", () => {
    const empty = drawn("...", "...");
    expect(cleared(empty)).toBe(true);
    expect(boxOf(empty.points, 3, 2)).toBeNull();
  });

  it("keeps its light and shade, as far apart as they can be", () => {
    const two = drawn("....", ".ab.", "....");
    cleared(two);
    shadeOnly(two.points);
    const shade = (at: number) => two.points[at * 4];
    expect([shade(5), shade(6)]).toEqual([255, 115]);
    const one = drawn("...", ".b.", "...");
    cleared(one);
    shadeOnly(one.points);
    expect(one.points[4 * 4]).toBe(255);
  });
});
