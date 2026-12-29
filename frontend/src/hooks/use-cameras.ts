import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

export const CAMERAS_KEY = ["cameras"];

/** The cameras there are. Asking has Meepearl take a new picture of each. */
export function useCameras(enabled = true) {
  return useQuery({
    queryKey: CAMERAS_KEY,
    queryFn: () => api.cameras(),
    refetchInterval: 5000,
    enabled,
  });
}
