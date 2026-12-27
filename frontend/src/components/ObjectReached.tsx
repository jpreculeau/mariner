import { useState } from "react";
import { extentOfImage, type Extent } from "@/lib/extent";
import { cn } from "@/lib/utils";

const PICTURE = "max-h-full max-w-full rounded-sm object-contain";

/**
 * The object of a print, lit up to the height reached: an approximation, by
 * the picture that the slicer put in the file. A print that is not whole, on
 * the home page and in the history, is drawn here and nowhere else; one that
 * is whole is its picture (see `Thumbnail`).
 */
export function ObjectReached({
  url,
  done,
  alt = "",
  onMissing,
}: {
  url: string;
  /** How much of it is printed, from 0 to 1. */
  done: number;
  alt?: string;
  onMissing: () => void;
}) {
  const [extent, setExtent] = useState<Extent | null>(null);
  // From the top of the picture down to where the print has come.
  const above = extent
    ? extent.bottom -
      Math.min(1, Math.max(0, done)) * (extent.bottom - extent.top)
    : 1;
  return (
    <span className="relative flex h-full max-w-full items-center justify-center">
      <img
        src={url}
        alt={alt}
        loading="lazy"
        className={cn(PICTURE, "opacity-30 grayscale")}
        onLoad={(event) => setExtent(extentOfImage(event.currentTarget))}
        onError={onMissing}
      />
      <img
        src={url}
        alt=""
        loading="lazy"
        data-reached={above.toFixed(3)}
        style={{ clipPath: `inset(${(above * 100).toFixed(1)}% 0 0 0)` }}
        className={cn(PICTURE, "absolute inset-0 m-auto")}
      />
    </span>
  );
}
