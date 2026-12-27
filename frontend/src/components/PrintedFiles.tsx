import { Thumbnail } from "@/components/Thumbnail";
import type { PrintedFile } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { outcomesOf } from "@/lib/prints";

interface PrintedFilesProps {
  files: PrintedFile[];
  onOpen: (file: PrintedFile) => void;
}

/** Files printed before, by what they look like: each opens its details. */
export function PrintedFiles({ files, onOpen }: PrintedFilesProps) {
  const { t, date } = useI18n();
  return (
    // Four side by side at most, fewer where the letters are large.
    <ul className="grid grid-cols-[repeat(auto-fill,minmax(max(min(100%,calc(8.25rem*var(--letters))),calc((100%-2.25rem)/4)),1fr))] gap-3">
      {files.map((file) => (
        <li key={file.path} className="min-w-0">
          <button
            onClick={() => onOpen(file)}
            className="flex h-full w-full flex-col gap-2 rounded-md border border-transparent bg-card p-2 pb-3 text-left text-sm transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Thumbnail file={file} className="h-28 w-full" />
            <span className="w-full px-1.5 text-base font-semibold leading-snug [overflow-wrap:anywhere]">
              {file.path}
            </span>
            <span className="mt-auto px-1.5 text-muted-foreground">
              <span className="block">{outcomesOf(file.prints, t)}</span>
              <span className="block">
                {t("prints.last", { date: date(file.prints.last_end_time) })}
              </span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
