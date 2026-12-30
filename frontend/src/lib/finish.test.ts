import { beforeEach, describe, expect, it } from "vitest";
import { finishAt, keepFinish, lastFinish } from "./finish";

const at = (day: number, hours: number, minutes = 0) =>
  new Date(2026, 0, day, hours, minutes).getTime();

describe("the time a print is to be over by", () => {
  beforeEach(() => localStorage.clear());

  it("is the next one the print can keep to", () => {
    // From 22:00, for two hours.
    expect(finishAt("08:00", 7200, at(1, 22))).toBe(at(2, 8));
    expect(finishAt("00:00", 7200, at(1, 22))).toBe(at(2, 0));
    // Too soon for tonight: tomorrow.
    expect(finishAt("23:59", 7200, at(1, 22))).toBe(at(2, 23, 59));
    // Longer than until then: the day after.
    expect(finishAt("08:00", 11 * 3600, at(1, 22))).toBe(at(3, 8));
  });

  it("is by the calendar when the clocks change", () => {
    const zone = process.env.TZ;
    process.env.TZ = "Europe/Paris";
    try {
      const eve = new Date(2026, 9, 24, 23, 0).getTime();
      const end = finishAt("23:00", 3600, eve)!;
      expect(new Date(end)).toEqual(new Date(2026, 9, 25, 23, 0));
      expect(end - eve).toBe(25 * 3600 * 1000);
    } finally {
      if (zone === undefined) delete process.env.TZ;
      else process.env.TZ = zone;
    }
  });

  it("is nothing while it is not a time", () => {
    for (const wrong of ["", "8:00", "24:00", "12:60", "noon"]) {
      expect(finishAt(wrong, 60, at(1, 12))).toBeNull();
    }
  });

  it("is kept for the next print", () => {
    expect(lastFinish()).toBe("08:00");
    keepFinish("18:30");
    expect(lastFinish()).toBe("18:30");
    keepFinish("");
    expect(lastFinish()).toBe("18:30");
    localStorage.setItem("meepearl.finishAt", "broken");
    expect(lastFinish()).toBe("08:00");
  });
});
