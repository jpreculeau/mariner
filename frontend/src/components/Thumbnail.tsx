import { useState } from "react";
import { Layers } from "lucide-react";
import { api, type FileEntry } from "@/lib/api";
import { cn } from "@/lib/utils";

/**
 * What a file prints, small, beside its name, which says it to those who do
 * not see it. An icon while the picture cannot be had: Mariner makes none
 * for a list during a print.
 */
export function Thumbnail({
  file,
  className,
}: {
  file: FileEntry;
  className?: string;
}) {
  const url = api.thumbnailUrl(file.path, file.last_modified ?? 0);
  const [failed, setFailed] = useState<string | null>(null);
  return (
    <span
      className={cn(
        "flex shrink-0 items-center justify-center overflow-hidden rounded-md bg-muted",
        className,
      )}
    >
      {failed === url ? (
        <Layers className="h-4 w-4 text-primary" aria-hidden />
      ) : (
        <img
          key={url}
          src={url}
          alt=""
          loading="lazy"
          decoding="async"
          className="h-full w-full object-contain"
          onError={() => setFailed(url)}
        />
      )}
    </span>
  );
}
