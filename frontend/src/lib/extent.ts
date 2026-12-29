/** From where to where, down a picture, something is drawn: 0 is its top. */
export interface Extent {
  top: number;
  bottom: number;
}

const WHOLE: Extent = { top: 0, bottom: 1 };
// The background is not always one colour: a gradient, a compressed picture.
const CLOSE = 24;

/** Where the rows are that differ from the corner of the picture. */
export function extentOf(
  points: ArrayLike<number>,
  width: number,
  height: number,
): Extent {
  const drawn = (row: number) => {
    for (let at = row * width * 4; at < (row + 1) * width * 4; at += 4) {
      for (let colour = 0; colour < 3; colour += 1) {
        if (Math.abs(points[at + colour] - points[colour]) > CLOSE) return true;
      }
    }
    return false;
  };
  let top = 0;
  while (top < height && !drawn(top)) top += 1;
  if (top === height) return WHOLE;
  let bottom = height;
  while (!drawn(bottom - 1)) bottom -= 1;
  return { top: top / height, bottom: bottom / height };
}

/**
 * Lets the page through where *points* only have the ground of the picture:
 * what is of the colour of its four corners, and touches its edge. Nothing to
 * do where the corners let it through already; false, and nothing done, where
 * they are not of one colour.
 */
export function clearGround(
  points: Uint8ClampedArray,
  width: number,
  height: number,
): boolean {
  const like = (at: number) =>
    points[at * 4 + 3] === 255 &&
    [0, 1, 2].every(
      (colour) => Math.abs(points[at * 4 + colour] - ground[colour]) <= CLOSE,
    );
  const ground = [points[0], points[1], points[2]];
  const last = width * height - 1;
  if (last < 0) return false;
  const corners = [0, width - 1, last - width + 1, last];
  if (corners.every((at) => points[at * 4 + 3] === 0)) return true;
  if (!corners.every(like)) return false;
  const next: number[] = [];
  const clear = (at: number) => {
    if (!like(at)) return;
    points[at * 4 + 3] = 0;
    next.push(at);
  };
  for (let x = 0; x < width; x += 1) {
    clear(x);
    clear(last - x);
  }
  for (let y = 0; y < height; y += 1) {
    clear(y * width);
    clear(y * width + width - 1);
  }
  for (let at = next.pop(); at !== undefined; at = next.pop()) {
    if (at % width > 0) clear(at - 1);
    if (at % width < width - 1) clear(at + 1);
    if (at >= width) clear(at - width);
    if (at + width <= last) clear(at + width);
  }
  return true;
}

/** Where, in points, what is left of a picture lies; null if nothing is. */
export function boxOf(
  points: ArrayLike<number>,
  width: number,
  height: number,
) {
  let [left, top, right, bottom] = [width, height, 0, 0];
  for (let at = 0; at < width * height; at += 1) {
    if (points[at * 4 + 3] === 0) continue;
    const x = at % width;
    const y = (at - x) / width;
    left = Math.min(left, x);
    right = Math.max(right, x + 1);
    top = Math.min(top, y);
    bottom = Math.max(bottom, y + 1);
  }
  return right
    ? { left, top, width: right - left, height: bottom - top }
    : null;
}

// The darkest of an object keeps this much of the colour it is given.
const DARKEST = 0.45;

/** Leaves of *points* their light and shade alone, as far apart as they can
 * be: the page gives them a colour (see `.piece`). */
export function shadeOnly(points: Uint8ClampedArray) {
  const light = (at: number) =>
    0.2126 * points[at] + 0.7152 * points[at + 1] + 0.0722 * points[at + 2];
  let [least, most] = [255, 0];
  for (let at = 0; at < points.length; at += 4) {
    if (points[at + 3] === 0) continue;
    least = Math.min(least, light(at));
    most = Math.max(most, light(at));
  }
  for (let at = 0; at < points.length; at += 4) {
    const share = most > least ? (light(at) - least) / (most - least) : 1;
    points.fill(255 * (DARKEST + (1 - DARKEST) * share), at, at + 3);
  }
}

/** What a picture of the page shows. */
export interface Looked {
  extent: Extent;
  /** The object alone, in its light and shade, in a square;
   * null where it cannot be told from its ground. */
  cut: string | null;
}

// The square the object is drawn in, in points, and the room round it.
const SIDE = 360;
const ROOM = 0.04;

const drawingOf = (width: number, height: number) => {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const drawing = canvas.getContext("2d", { willReadFrequently: true });
  if (!drawing) throw new Error("nothing to draw on");
  return drawing;
};

/** All of it, as it is, if it cannot be looked at. */
export function lookAt(image: HTMLImageElement): Looked {
  const { naturalWidth: width, naturalHeight: height } = image;
  try {
    const whole = drawingOf(width, height);
    whole.drawImage(image, 0, 0);
    const picture = whole.getImageData(0, 0, width, height);
    const extent = extentOf(picture.data, width, height);
    if (!clearGround(picture.data, width, height)) return { extent, cut: null };
    const box = boxOf(picture.data, width, height);
    if (!box) return { extent, cut: null };
    shadeOnly(picture.data);
    whole.putImageData(picture, 0, 0);

    const square = drawingOf(SIDE, SIDE);
    const scale = (SIDE * (1 - 2 * ROOM)) / Math.max(box.width, box.height);
    const wide = box.width * scale;
    const high = box.height * scale;
    const top = (SIDE - high) / 2;
    square.imageSmoothingQuality = "high";
    square.drawImage(
      whole.canvas,
      box.left,
      box.top,
      box.width,
      box.height,
      (SIDE - wide) / 2,
      top,
      wide,
      high,
    );
    return {
      extent: { top: top / SIDE, bottom: (top + high) / SIDE },
      cut: square.canvas.toDataURL(),
    };
  } catch {
    return { extent: WHOLE, cut: null };
  }
}
