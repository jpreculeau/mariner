import { Thumbnail } from "@/components/Thumbnail";
import type { PrintedFile } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { countOf, outcomesOf } from "@/lib/prints";
import { cn } from "@/lib/utils";

interface PrintedFilesProps {
  files: PrintedFile[];
  onOpen: (file: PrintedFile) => void;
  /** Three on a line, with how many times alone. */
  small?: boolean;
}

/** Files printed before, by what they look like: each opens. */
export function PrintedFiles({
  files,
  onOpen,
  small = false,
}: PrintedFilesProps) {
  const { t, date } = useI18n();
  return (
    // Fewer side by side where the letters are large.
    <ul
      className={cn(
        "grid",
        small
          ? "grid-cols-[repeat(auto-fill,minmax(max(min(100%,calc(5.25rem*var(--letters))),calc((100%-1.25rem)/3)),1fr))] gap-2.5"
          : "grid-cols-[repeat(auto-fill,minmax(max(min(100%,calc(8.25rem*var(--letters))),calc((100%-2.25rem)/4)),1fr))] gap-3",
      )}
    >
      {files.map((file) => {
        const count = countOf(file);
        return (
          <li key={file.path} className="min-w-0">
            <button
              onClick={() => onOpen(file)}
              title={small ? file.filename : undefined}
              className="flex h-full w-full flex-col gap-2 rounded-md border border-transparent bg-card p-2 pb-3 text-left text-sm transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <Thumbnail
                file={file}
                className={cn("w-full", small ? "h-20" : "h-28")}
              />
              <span
                className={cn(
                  "w-full px-1 font-semibold leading-snug [overflow-wrap:anywhere]",
                  !small && "text-base",
                )}
              >
                {/* What nearly all end with would take a line of its own. */}
                {small ? file.filename.replace(/(.)\.[^.]+$/, "$1") : file.path}
              </span>
              <span className="mt-auto px-1 text-muted-foreground">
                {small ? (
                  t(count === 1 ? "prints.once" : "prints.times", { count })
                ) : (
                  <>
                    <span className="block">{outcomesOf(file.prints, t)}</span>
                    <span className="block">
                      {t("prints.last", {
                        date: date(file.prints.last_end_time),
                      })}
                    </span>
                  </>
                )}
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
