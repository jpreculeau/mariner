import type { ReactNode } from "react";
import { TriangleAlert } from "lucide-react";
import type { FileDetailsResponse, FileInside, Misfit } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { formatCount } from "@/lib/i18n/core";

/**
 * What is to be seen about a file before it is printed: nothing where nothing
 * was found, which does not say that all is well.
 */
export function FileWarnings({ details }: { details: FileDetailsResponse }) {
  const { t, number } = useI18n();
  const { misfit, too_tall_mm, vat_ml, inside, height_mm } = details;
  return (
    <>
      {misfit && <MisfitWarning misfit={misfit} />}
      {too_tall_mm !== null && (
        <Warning title={t("file.tooTall")}>
          {t("file.tooTall.text", {
            file: number(height_mm, 1),
            printer: number(too_tall_mm, 1),
          })}
        </Warning>
      )}
      {inside.found && <Found found={inside.found} layer={inside.layer} />}
      {vat_ml !== null && (
        <p className="font-medium">
          {t("file.vat", { volume: number(vat_ml, 0) })}
        </p>
      )}
    </>
  );
}

const FOUND = {
  damaged: "file.damaged",
  empty_layer: "file.emptyLayer",
} as const;

function Found({
  found,
  layer,
}: {
  found: NonNullable<FileInside["found"]>;
  layer: number | null;
}) {
  const { t, lang } = useI18n();
  const said = FOUND[found];
  return (
    <Warning
      title={
        layer === null
          ? t(said)
          : t(`${said}.at`, { layer: formatCount(lang, layer) })
      }
    >
      {t(`${said}.text`)}
    </Warning>
  );
}

/** That a file was sliced for another printer, and what tells. */
function MisfitWarning({ misfit }: { misfit: Misfit }) {
  const { t, number } = useI18n();
  const size = misfit.differs === "size";
  const sides = (values: number[]) =>
    values.map((v) => (size ? number(v, 1) : `${v}`)).join("\u00a0×\u00a0") +
    (size ? "\u00a0mm" : "");
  return (
    <Warning
      title={
        misfit.sliced_for
          ? t("file.misfit.for", { printer: misfit.sliced_for })
          : t("file.misfit")
      }
    >
      {t(size ? "file.misfit.size" : "file.misfit.resolution", {
        file: sides(misfit.file),
        printer: sides(misfit.printer),
      })}
    </Warning>
  );
}

function Warning({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex gap-3 rounded-md border border-danger p-3 text-sm">
      <TriangleAlert className="h-5 w-5 shrink-0 text-danger" aria-hidden />
      <div className="min-w-0 [overflow-wrap:anywhere]">
        <p className="font-semibold">{title}</p>
        <p className="mt-1 text-muted-foreground">{children}</p>
      </div>
    </div>
  );
}
