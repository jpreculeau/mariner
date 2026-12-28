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
  const file = small ? "figurine-small" : "figurine";
  const shape = {
    maskImage: `url(/${file}.svg)`,
    WebkitMaskImage: `url(/${file}.svg)`,
    mixBlendMode: "normal" as const,
  };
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
        {done < 1 && <span className="piece piece-left" style={shape} />}
        <span
          className="absolute inset-0"
          data-reached={done.toFixed(3)}
          style={
            done < 1
              ? { clipPath: `inset(${((1 - done) * 100).toFixed(1)}% 0 0 0)` }
              : undefined
          }
        >
          <span className="piece" style={shape} />
        </span>
      </span>
    </span>
  );
}
