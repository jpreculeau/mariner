import { describe, expect, it } from "vitest";
import { HIGH, KEPT, type Frame, verdictOf, WIDE } from "./movement";

/** A picture with a plate at some height, as a camera would give it. */
function frame(
  turn: number,
  height: number | null,
  { every = 17, light = 0, spread = 1, print = turn, passer = false } = {},
): Frame {
  const cells = Array.from({ length: WIDE * HIGH }, (_, at) => {
    const x = at % WIDE;
    const y = Math.floor(at / WIDE);
    // Of the camera itself: never twice the same.
    const noise = ((at * 7 + turn * 13) % 5) - 2;
    const plate =
      height !== null && x > 20 && x < 44 && y >= height && y < height + 6;
    const body = passer && x < 40 ? 90 : 0;
    return (
      light + spread * (60 + (y % 12) * 5 + (plate ? 80 : 0)) + noise + body
    );
  });
  return { at: 1000 + turn * every, print, cells };
}

const frames = (
  count: number,
  height: (turn: number) => number | null,
  more = {},
) =>
  Array.from({ length: count }, (_, turn) => frame(turn, height(turn), more));

const upAndDown = (turn: number) => [30, 18, 24, 12][turn % 4];

describe("what pictures one after the other say", () => {
  it("is nothing yet with a few", () => {
    expect(verdictOf([])).toEqual({ says: "looking" });
    expect(verdictOf(frames(3, upAndDown))).toEqual({ says: "looking" });
    expect(verdictOf(frames(12, () => 30))).toEqual({ says: "looking" });
  });

  it("is that a plate moves, and when it last did", () => {
    expect(verdictOf(frames(4, upAndDown))).toEqual({
      says: "moving",
      at: 1000 + 3 * 17,
    });
  });

  it("is that nothing does, and since when", () => {
    expect(verdictOf(frames(18, () => 30))).toEqual({
      says: "still",
      since: 1000,
      at: 1000 + 17 * 17,
    });
  });

  it("changes once the plate stops", () => {
    const stops = (turn: number) => (turn < 4 ? upAndDown(turn) : 30);
    expect(verdictOf(frames(5, stops)).says).toBe("moving");
    expect(verdictOf(frames(16, stops)).says).toBe("looking");
    expect(verdictOf(frames(20, stops))).toEqual({
      says: "still",
      since: 1000 + 4 * 17,
      at: 1000 + 19 * 17,
    });
  });

  it("remembers since when, past the pictures that are kept", () => {
    const hour = frames(60, () => 30);
    const first = verdictOf(hour.slice(0, KEPT));
    expect(verdictOf(hour.slice(-KEPT), first)).toEqual({
      says: "still",
      since: 1000,
      at: hour[59].at,
    });
    expect(verdictOf(frames(4, upAndDown), first).says).toBe("moving");
    expect(verdictOf(hour.slice(-KEPT), { says: "moving", at: 1 })).toEqual({
      says: "still",
      since: hour[60 - KEPT].at,
      at: hour[59].at,
    });
  });

  it("does not take somebody who passes for the plate", () => {
    const passed = frames(5, () => 30);
    passed[2] = frame(2, 30, { passer: true });
    expect(verdictOf(passed).says).toBe("looking");
  });

  it("does not take a light that changes for a movement", () => {
    const lit = frames(18, () => 30);
    for (const turn of [3, 4, 5, 9]) lit[turn] = frame(turn, 30, { light: 40 });
    expect(verdictOf(lit).says).not.toBe("moving");
  });

  it("does not take the same picture given again for a plate at rest", () => {
    expect(verdictOf(frames(KEPT, () => 30, { print: 1 }))).toEqual({
      says: "unsure",
    });
  });

  it("does not answer for a camera that sees next to nothing", () => {
    expect(verdictOf(frames(KEPT, () => null, { spread: 0 }))).toEqual({
      says: "unsure",
    });
  });

  it("starts again after a time nobody looked", () => {
    const back = [...frames(7, upAndDown), ...frames(4, () => 30)];
    back.slice(7).forEach((one, at) => (one.at = 20000 + at * 17));
    for (const seen of [8, 9, 10])
      expect(verdictOf(back.slice(0, seen))).toEqual({ says: "looking" });
  });

  it("sees a small movement under a light that changes", () => {
    const small = frames(4, upAndDown);
    small.forEach((one, turn) => {
      one.cells = one.cells.map((cell) => cell + (turn % 2) * 40);
    });
    expect(verdictOf(small).says).toBe("moving");
    const none = frames(15, () => 30);
    none.forEach((one, turn) => {
      one.cells = one.cells.map((cell) => cell + (turn % 2) * 40);
    });
    expect(verdictOf(none).says).toBe("still");
  });

  it("does not take a reflection for a movement", () => {
    const shiny = frames(15, () => 30);
    shiny.forEach((one, turn) => {
      for (let at = 0; at < 7; at += 1) one.cells[at] += (turn % 2) * 90;
    });
    expect(verdictOf(shiny).says).toBe("still");
  });

  it("does not take changes each at another place for the plate", () => {
    const here = frames(4, () => 30);
    here.forEach((one, turn) => {
      for (let at = 0; at < 60; at += 1) one.cells[turn * 200 + at] += 90;
    });
    // Each is seen when it comes, and when it is gone: one of them alone.
    for (const [turn, one] of here.entries())
      for (let before = 0; before < turn; before += 1)
        for (let at = 0; at < 60; at += 1) one.cells[before * 200 + at] += 90;
    expect(verdictOf(here).says).toBe("looking");
  });

  it("does not take a camera that is moved about for the plate", () => {
    const moved = frames(4, () => 30);
    moved.forEach((one, turn) => {
      one.cells = one.cells.map((cell, at) =>
        at % WIDE < 30 ? cell + (turn % 2) * 90 : cell,
      );
    });
    expect(verdictOf(moved).says).toBe("looking");
  });

  it("says that nothing moves after fourteen times, and not before", () => {
    expect(verdictOf(frames(14, () => 30)).says).toBe("looking");
    expect(verdictOf(frames(15, () => 30)).says).toBe("still");
  });

  it("does not answer for pictures that cannot be read", () => {
    const blind = frames(KEPT, () => 30).map((one) => ({ ...one, cells: [] }));
    expect(verdictOf(blind)).toEqual({ says: "unsure" });
  });

  it("does not answer for the time nobody looked", () => {
    const back = frames(18, () => 30);
    for (const one of back.slice(9)) one.at += 3600;
    expect(verdictOf(back)).toEqual({ says: "looking" });
  });
});
