import { useEffect, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { FileDetailDialog } from "@/components/FileDetailDialog";
import { PrintedFiles } from "@/components/PrintedFiles";
import { Button } from "@/components/ui/button";
import { api, type PrintedFile } from "@/lib/api";
import { focusContent, useFocusWithin } from "@/hooks/use-focus-within";
import { useI18n } from "@/lib/i18n";
import { PRINTED_FILES } from "@/lib/prints";

const SHOWN = 4;

interface PrintAgainProps {
  /** Whether nothing is printing, on a printer that answers. */
  atRest: boolean;
  /** When the last print known ended: another one changes the list. */
  lastEnd: number | undefined;
}

/** The files printed last, on the dashboard while nothing is printing. */
export function PrintAgain({ atRest, lastEnd }: PrintAgainProps) {
  const { t } = useI18n();
  const [chosen, setChosen] = useState<PrintedFile | null>(null);
  const [open, setOpen] = useState(false);
  const { data } = useQuery({
    queryKey: [...PRINTED_FILES, SHOWN, lastEnd],
    enabled: atRest,
    placeholderData: keepPreviousData,
    // One more tells that there are others.
    queryFn: () => api.printedFiles(SHOWN + 1),
  });

  // The file that had focus goes with a print that begins, or once it is
  // deleted: the page's content has it then, not the top of the page.
  const focus = useFocusWithin();
  useEffect(() => {
    if (!focus.lost()) return;
    focusContent();
    focus.forget();
    // `focus` is new at every drawing; what it notes is not.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, atRest]);

  // Nothing to say where there is none, nor where they cannot be had: the
  // files are all on their own page.
  const files = atRest ? (data?.files ?? []) : [];
  return (
    <div {...focus.area}>
      {files.length > 0 && (
        <section
          aria-labelledby="print-again"
          className="mt-6 rounded-lg border bg-card p-6"
        >
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <h2 id="print-again" className="text-base font-semibold">
              {t("printAgain.title")}
            </h2>
            {files.length > SHOWN && (
              <Button asChild variant="link" size="sm">
                <Link to="/files?show=recent">{t("printAgain.all")}</Link>
              </Button>
            )}
          </div>
          <PrintedFiles
            files={files.slice(0, SHOWN)}
            onOpen={(file) => {
              setChosen(file);
              setOpen(true);
            }}
          />
        </section>
      )}
      {/* Stays when the printer does not answer for a moment: it is being
          read. */}
      <FileDetailDialog file={chosen} open={open} onOpenChange={setOpen} />
    </div>
  );
}
