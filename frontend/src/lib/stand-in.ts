import { remember, remembered } from "@/lib/storage";

/** What is drawn for a file that has no picture. */
export const standIns = ["tower", "figurine"] as const;
export type StandIn = (typeof standIns)[number];

const KEY = "meepearl-stand-in";
// For this visit, in a browser that keeps nothing.
let chosen: StandIn | null = null;
const followers = new Set<() => void>();

/** The one chosen; the tower until then. */
export function standInChosen(): StandIn {
  const kept = chosen ?? remembered(KEY);
  return standIns.find((one) => one === kept) ?? standIns[0];
}

export function chooseStandIn(standIn: StandIn) {
  chosen = standIn;
  remember(KEY, standIn);
  for (const follower of followers) follower();
}

/** Call *follower* whenever another is chosen, until what is returned is. */
export function followStandIn(follower: () => void): () => void {
  followers.add(follower);
  return () => followers.delete(follower);
}
