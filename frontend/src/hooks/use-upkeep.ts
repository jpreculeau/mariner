import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

export const UPKEEP = ["upkeep"];

/** What the film, the screen and the filter have done. */
export function useUpkeep() {
  return useQuery({
    queryKey: UPKEEP,
    queryFn: () => api.upkeep(),
    // For a dashboard that is left open.
    refetchInterval: 60_000,
  });
}
