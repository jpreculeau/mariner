import { useState } from "react";
import { Layers } from "lucide-react";
import { Piece } from "@/components/Piece";
import { useCutOut } from "@/hooks/use-cut-out";
import { api, type FileEntry } from "@/lib/api";
import { cn } from "@/lib/utils";

/**
 * What a file prints, small, beside its name, which says it to those who do
 * not see it. An icon while the picture cannot be had: Meepearl makes none
 * for a list during a print.
 */
export function Thumbnail({
  file,
  className,
  large = false,
}: {
  file: FileEntry;
  className?: string;
  /** The picture is what the card is about. */
  large?: boolean;
}) {
  const url = api.thumbnailUrl(file.path, file.last_modified ?? 0);
  const { looked, onLoad } = useCutOut(url);
  const [failed, setFailed] = useState<string | null>(null);
  return (
    <span
      className={cn(
        "flex shrink-0 items-center justify-center overflow-hidden rounded-sm bg-muted",
        className,
      )}
    >
      {failed === url ? (
        <Layers
          className={cn(
            "text-muted-foreground",
            large ? "h-10 w-10" : "h-5 w-5",
          )}
          aria-hidden
        />
      ) : looked?.cut ? (
        <Piece cut={looked.cut} />
      ) : (
        <img
          key={url}
          src={url}
          alt=""
          loading="lazy"
          decoding="async"
          className={cn(
            "object-contain",
            large ? "max-h-full max-w-full rounded-sm" : "h-full w-full",
            // Not one picture, then another.
            !looked && "opacity-0",
          )}
          onLoad={onLoad}
          onError={() => setFailed(url)}
        />
      )}
    </span>
  );
}
