import { useEffect, useRef, useState } from "react";
import { useCameraPicture } from "@/hooks/use-camera-picture";
import { useCameras } from "@/hooks/use-cameras";
import type { CameraNow } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import {
  type Frame,
  frameOf,
  KEPT,
  TOO_LONG_SECS,
  type Verdict,
  verdictOf,
} from "@/lib/movement";

// A plate that is at rest in every picture for so long is not between two
// layers, however long these are.
const STOPPED_SECS = 15 * 60;

/** What one camera sees, given back each time that changes. */
function Watched({
  camera,
  onSeen,
}: {
  camera: CameraNow;
  onSeen: (id: string, seen: Verdict) => void;
}) {
  const { id } = camera;
  const shown = useCameraPicture(camera);
  const picture = shown?.picture;
  const at = shown?.at;
  const frames = useRef<Frame[]>([]);
  const said = useRef<Verdict>(undefined);
  useEffect(() => {
    if (!picture || at === undefined) return;
    let gone = false;
    frameOf(picture, at)
      // One that cannot be read counts as one that says nothing.
      .catch(() => ({ at, print: 0, cells: [] }))
      .then((frame) => {
        const before = frames.current[frames.current.length - 1];
        if (gone || (before && before.at >= frame.at)) return;
        frames.current = [...frames.current, frame].slice(-KEPT);
        said.current = verdictOf(frames.current, said.current);
        onSeen(id, said.current);
      });
    return () => {
      gone = true;
    };
  }, [picture, at, id, onSeen]);
  return null;
}

/** All of them together: one that sees a movement is enough. */
function together(seen: Verdict[]): Verdict {
  const moving = seen.flatMap((one) => (one.says === "moving" ? [one.at] : []));
  if (moving.length) return { says: "moving", at: Math.max(...moving) };
  if (seen.some(({ says }) => says === "looking")) return { says: "looking" };
  // The one that has looked for the shortest time says how long it is sure of.
  const still = seen.flatMap((one) => (one.says === "still" ? [one] : []));
  still.sort((one, other) => other.since - one.since);
  return still[0] ?? { says: "unsure" };
}

/**
 * Whether the print seems to go on, told by the cameras once the printer does
 * not answer. It is said, and nothing else: nothing is started or stopped by it.
 */
export function StillMoving() {
  const { t, clock } = useI18n();
  const { data, dataUpdatedAt } = useCameras();
  const [seen, setSeen] = useState<
    Record<string, { says: Verdict; heard: number }>
  >({});
  const onSeen = useRef((id: string, one: Verdict) =>
    setSeen((before) => ({
      ...before,
      [id]: { says: one, heard: Date.now() },
    })),
  ).current;
  const cameras = data?.cameras ?? [];
  // One that has just failed still counts: it may be the one that saw the plate.
  const there = cameras.filter(
    ({ id, problem }) =>
      !problem ||
      (seen[id] && dataUpdatedAt - seen[id].heard <= TOO_LONG_SECS * 1000),
  );
  const says = together(
    there.map(({ id }) => seen[id]?.says ?? { says: "looking" }),
  );
  return (
    <>
      {/* One that misses a picture keeps those it gave. */}
      {cameras.map((camera) => (
        <Watched key={camera.id} camera={camera} onSeen={onSeen} />
      ))}
      {there.length > 0 && (
        <p className="mt-3 leading-relaxed">
          {says.says === "moving"
            ? t("dashboard.lost.moving", { time: clock(says.at) })
            : says.says === "still"
              ? t(
                  says.at - says.since < STOPPED_SECS
                    ? "dashboard.lost.still"
                    : "dashboard.lost.stopped",
                  { time: clock(says.since) },
                )
              : t(
                  says.says === "looking"
                    ? "dashboard.lost.looking"
                    : "dashboard.lost.unsure",
                )}
        </p>
      )}
    </>
  );
}
