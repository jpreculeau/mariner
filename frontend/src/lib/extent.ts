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

/** The same of a picture of the page; all of it if it cannot be looked at. */
export function extentOfImage(image: HTMLImageElement): Extent {
  const { naturalWidth: width, naturalHeight: height } = image;
  try {
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const drawing = canvas.getContext("2d", { willReadFrequently: true });
    if (!drawing) return WHOLE;
    drawing.drawImage(image, 0, 0);
    return extentOf(
      drawing.getImageData(0, 0, width, height).data,
      width,
      height,
    );
  } catch {
    return WHOLE;
  }
}
