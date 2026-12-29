/**
 * Whether something still moves before a camera, told by its pictures alone,
 * in the browser: nothing is asked of the computer beside the printer.
 */

/** What is kept of a picture: how light it is, in so many squares. */
export const WIDE = 64;
export const HIGH = 48;

export interface Frame {
  /** When it was taken, in seconds. */
  at: number;
  /** The same for the very same picture. */
  print: number;
  /** None where the picture could not be read. */
  cells: number[];
}

export type Verdict =
  | { says: "looking" | "unsure" }
  | { says: "moving"; at: number }
  | { says: "still"; since: number; at: number };

/** How many pictures are kept: with so many and no answer, there is none. */
export const KEPT = 24;

// What a camera makes of a place that does not change, at most.
const NOISE = 14;
// Fewer squares are a reflection; more are the light, or the camera itself.
const FEWEST = 8;
const MOST = 0.4 * WIDE * HIGH;
// Under this, nothing would be seen to move: it is dark, or covered.
const LEAST_SPREAD = 6;
// Nobody looked in between: what was seen before is of no use any more.
export const TOO_LONG_SECS = 120;

// The plate goes up and down again and again, at about the same place;
// somebody passes once.
const LATELY = 6;
const TIMES = 3;
// A plate is at the same place many times in a row under long exposures: some
// four minutes of it before anything is said.
const STILL_TIMES = 14;

const middle = (values: number[]) =>
  [...values].sort((one, other) => one - other)[values.length >> 1];

function spreadOf(cells: number[]): number {
  if (!cells.length) return 0;
  const mean = cells.reduce((sum, cell) => sum + cell, 0) / cells.length;
  const squares = cells.reduce((sum, cell) => sum + (cell - mean) ** 2, 0);
  return Math.sqrt(squares / cells.length);
}

/** The squares that changed; null where that cannot be told. */
function changed(before: Frame, after: Frame): number[] | null {
  if (before.print === after.print) return null;
  if (Math.min(spreadOf(before.cells), spreadOf(after.cells)) < LEAST_SPREAD)
    return null;
  const by = after.cells.map((cell, at) => cell - before.cells[at]);
  // A light that goes up or down does so everywhere.
  const everywhere = middle(by);
  const there = by.flatMap((change, at) =>
    Math.abs(change - everywhere) > NOISE ? [at] : [],
  );
  if (there.length > MOST) return null;
  return there.length < FEWEST ? [] : there;
}

/**
 * What *all* the pictures, from the first to the last taken, say together. *before* is
 * what was said with the last but one: it knows of those no longer kept.
 */
export function verdictOf(all: Frame[], before?: Verdict): Verdict {
  let first = all.length - 1;
  while (first > 0 && all[first].at - all[first - 1].at <= TOO_LONG_SECS)
    first -= 1;
  const frames = all.slice(Math.max(first, 0));
  const steps = frames
    .slice(1)
    .map((frame, at) => ({ frame, there: changed(frames[at], frame) }));

  const moved = steps.slice(-LATELY).filter(({ there }) => there?.length);
  const times = new Map<number, number>();
  for (const { there } of moved)
    for (const at of there!) times.set(at, (times.get(at) ?? 0) + 1);
  if (moved.length >= TIMES && [...times.values()].some((count) => count > 1))
    return { says: "moving", at: moved[moved.length - 1].frame.at };

  let still = 0;
  while (
    still < steps.length &&
    steps[steps.length - 1 - still].there?.length === 0
  )
    still += 1;
  if (still >= STILL_TIMES)
    return {
      says: "still",
      since:
        before?.says === "still"
          ? before.since
          : frames[frames.length - 1 - still].at,
      at: frames[frames.length - 1].at,
    };

  return { says: frames.length < KEPT ? "looking" : "unsure" };
}

// Each square is the mean of so many points across and down.
const FINE = 4;

const drawing = (width: number, height: number) => {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  return canvas.getContext("2d", { willReadFrequently: true });
};

/** What is kept of *picture*; rejects where it cannot be read. */
export async function frameOf(picture: Blob, at: number): Promise<Frame> {
  const bytes = new Uint8Array(await picture.arrayBuffer());
  let print = bytes.length;
  for (const byte of bytes) print = (Math.imul(print, 31) + byte) | 0;

  const [width, height] = [WIDE * FINE, HIGH * FINE];
  const drawn = drawing(width, height);
  if (!drawn) throw new Error("nothing to draw on");
  const image = await createImageBitmap(picture);
  drawn.drawImage(image, 0, 0, width, height);
  image.close();
  const { data } = drawn.getImageData(0, 0, width, height);
  const cells = Array<number>(WIDE * HIGH).fill(0);
  for (let point = 0; point < width * height; point += 1) {
    const x = Math.floor((point % width) / FINE);
    const y = Math.floor(point / width / FINE);
    const [red, green, blue] = data.subarray(point * 4, point * 4 + 3);
    cells[y * WIDE + x] +=
      (0.2126 * red + 0.7152 * green + 0.0722 * blue) / FINE ** 2;
  }
  return { at, print, cells };
}
