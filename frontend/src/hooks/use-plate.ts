import { useContext } from "react";
import { useQuery } from "@tanstack/react-query";
import { AccessContext } from "@/lib/access";
import { api, type PlateLook } from "@/lib/api";

export const PLATE = ["plate"];

/** What the plate does; null where it is not to be moved from this page.
 * Asked whatever the printer says: it may say nothing while its plate moves. */
export function usePlate(isMoved: boolean): PlateLook | null {
  const fromInternet = useContext(AccessContext)?.fromInternet ?? false;
  const asks = isMoved && !fromInternet;
  const { data } = useQuery({
    queryKey: PLATE,
    queryFn: () => api.plate(),
    refetchInterval: ({ state }) => (state.data?.moving ? 2000 : 5000),
    enabled: asks,
  });
  return asks && data?.possible ? data : null;
}
