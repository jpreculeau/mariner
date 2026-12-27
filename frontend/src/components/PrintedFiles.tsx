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
    <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {files.map((file) => (
        <li key={file.path} className="min-w-0">
          <button
            onClick={() => onOpen(file)}
            className="flex h-full w-full flex-col gap-2 rounded-md border bg-card p-2 text-left text-xs transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Thumbnail file={file} className="h-28 w-full" />
            <span className="w-full break-all font-mono text-sm">
              {file.path}
            </span>
            <span className="mt-auto text-muted-foreground">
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
