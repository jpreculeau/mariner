import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

/** What the printer is doing, asked again *every* so many milliseconds. */
export function usePrintStatus(every: number | false) {
  return useQuery({
    queryKey: ["printStatus"],
    queryFn: () => api.printStatus(),
    refetchInterval: every,
  });
}
