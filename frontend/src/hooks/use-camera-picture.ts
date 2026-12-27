import { useEffect, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api, type CameraNow } from "@/lib/api";

/** The address of a picture held here, let go with it. */
export function usePictureUrl(picture: Blob | undefined): string | null {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!picture) {
      setUrl(null);
      return;
    }
    const made = URL.createObjectURL(picture);
    setUrl(made);
    return () => URL.revokeObjectURL(made);
  }, [picture]);
  return url;
}

/** The last picture of one camera, and when it was taken. */
export function useCameraPicture({ id, taken_at, problem }: CameraNow) {
  const { data } = useQuery({
    queryKey: ["camera-picture", id, taken_at],
    queryFn: async () => ({
      picture: await api.cameraPicture(id),
      at: taken_at as number,
    }),
    enabled: taken_at !== null,
    // The one before stays until the next is there, and is then let go.
    placeholderData: keepPreviousData,
    gcTime: 0,
    staleTime: Infinity,
  });
  const url = usePictureUrl(data?.picture);
  return problem || !url || !data ? null : { url, at: data.at };
}
