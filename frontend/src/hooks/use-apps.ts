import { useQuery } from "@tanstack/react-query";
import { useFromInternet } from "@/lib/access";
import { api } from "@/lib/api";

export const APPS_KEY = ["apps"];

/** What Meepearl says of the applications that follow the prints. */
export function useApps() {
  const fromInternet = useFromInternet();
  return useQuery({
    queryKey: APPS_KEY,
    queryFn: () => api.apps(),
    // Told and answered at home alone.
    enabled: !fromInternet,
    // Somebody stands in front of the application, waiting for the answer.
    refetchInterval: ({ state }) => (state.data?.enabled ? 5000 : false),
  });
}
