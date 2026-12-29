import { useContext } from "react";
import { useQuery } from "@tanstack/react-query";
import { AccessContext } from "@/lib/access";
import { api, type RobotsLook } from "@/lib/api";

export const ROBOTS = ["robots"];

/** The robots, and what they do; null where none is asked from this page.
 * Asked whatever the printer says: one may be at work all the same. */
export function useRobots(): RobotsLook | null {
  const fromInternet = useContext(AccessContext)?.fromInternet ?? false;
  const { data } = useQuery({
    queryKey: ROBOTS,
    queryFn: () => api.robots(),
    refetchInterval: ({ state }) => (state.data?.working ? 2000 : 5000),
    enabled: !fromInternet,
  });
  return fromInternet ? null : (data ?? null);
}
