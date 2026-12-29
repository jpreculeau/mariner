import { useQuery, useQueryClient, type QueryKey } from "@tanstack/react-query";
import { api, type FileDetailsResponse } from "@/lib/api";

const EVERY_MS = 5000;

const besidesInside = (details: FileDetailsResponse) =>
  JSON.stringify({ ...details, inside: null });

/**
 * While a file whose details are shown is still to be gone through, asks for
 * them again. On its own rather than by the query that read them: the picture
 * is not fetched anew each time, nor do the details go when one asking fails.
 */
export function useGoneThrough(
  queryKey: QueryKey,
  details: FileDetailsResponse | undefined,
) {
  const queryClient = useQueryClient();
  const path = details?.path;
  useQuery({
    queryKey: ["goneThrough", ...queryKey],
    queryFn: async () => {
      const now = await api.fileDetails(path!);
      const was = queryClient.getQueryState<FileDetailsResponse>(queryKey);
      const same = was?.data && besidesInside(was.data) === besidesInside(now);
      queryClient.setQueryData(queryKey, now, {
        updatedAt: same ? was.dataUpdatedAt : undefined,
      });
      return now.inside.done;
    },
    enabled: details?.inside.done === false,
    // It was asked just now.
    initialData: false,
    staleTime: Infinity,
    gcTime: 0,
    refetchInterval: EVERY_MS,
  });
}
