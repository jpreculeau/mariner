import { useSyncExternalStore } from "react";
import { DrawnShape } from "@/components/DrawnShape";
import { Figurine } from "@/components/Figurine";
import { followStandIn, standInChosen, type StandIn } from "@/lib/stand-in";
import { cn } from "@/lib/utils";

/**
 * In the place of the picture that a file does not have: a tower, as those
 * who print in resin start with, or the figurine, as chosen in the settings.
 */
export function StandIn({
  which,
  reached = 0,
  small = false,
  className,
}: {
  /** Rather than the one chosen. */
  which?: StandIn;
  /** How far a print is, from 0 to 1: nothing says that it is the object. */
  reached?: number;
  /** Fewer and thicker layers, for less than some forty pixels. */
  small?: boolean;
  className?: string;
}) {
  const chosen = useSyncExternalStore(followStandIn, standInChosen);
  if ((which ?? chosen) === "figurine") {
    return <Figurine reached={reached} small={small} className={className} />;
  }
  return (
    <span
      className={cn("figurine relative block aspect-square", className)}
      aria-hidden="true"
      data-tower
    >
      <DrawnShape
        file={small ? "tower-small" : "tower"}
        done={Math.min(1, Math.max(0, reached))}
      />
    </span>
  );
}
