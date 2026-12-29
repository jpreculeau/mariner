import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { WAITING } from "@/lib/prints";

/** The print that waits for the right temperature, if there is one. */
export function useWaiting() {
  return useQuery({
    queryKey: WAITING,
    queryFn: () => api.waiting(),
    refetchInterval: 5000,
  });
}
