import { DrawnShape } from "@/components/DrawnShape";
import { cn } from "@/lib/utils";

/**
 * The figurine of Meepearl, in layers and in the colours of the theme (see
 * `.piece`): a body that goes up with a print, and a pearl once it is over.
 */
export function Figurine({
  reached = 1,
  small = false,
  className,
}: {
  /** How far a print is, from 0 to 1. */
  reached?: number;
  /** Fewer and thicker layers, for less than some forty pixels. */
  small?: boolean;
  className?: string;
}) {
  const done = Math.min(1, Math.max(0, reached));
  return (
    <span
      className={cn("figurine relative block aspect-square", className)}
      aria-hidden="true"
    >
      <span
        className={cn(
          "absolute left-1/2 aspect-square -translate-x-1/2 rounded-full",
          done === 1 ? "figurine-pearl" : "figurine-ring",
        )}
        data-pearl
      />
      <span className="absolute inset-x-0 top-[42.5%] h-[48.5%]">
        <DrawnShape file={small ? "figurine-small" : "figurine"} done={done} />
      </span>
    </span>
  );
}
