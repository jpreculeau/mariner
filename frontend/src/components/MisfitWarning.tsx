import { TriangleAlert } from "lucide-react";
import type { Misfit } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

/** That a file was sliced for another printer, and what tells. */
export function MisfitWarning({ misfit }: { misfit: Misfit }) {
  const { t, number } = useI18n();
  const size = misfit.differs === "size";
  const sides = (values: number[]) =>
    values.map((v) => (size ? number(v, 1) : `${v}`)).join("\u00a0×\u00a0") +
    (size ? "\u00a0mm" : "");
  return (
    <div className="flex gap-3 rounded-md border border-danger p-3 text-sm">
      <TriangleAlert className="h-5 w-5 shrink-0 text-danger" aria-hidden />
      <div className="min-w-0 [overflow-wrap:anywhere]">
        <p className="font-semibold">
          {misfit.sliced_for
            ? t("file.misfit.for", { printer: misfit.sliced_for })
            : t("file.misfit")}
        </p>
        <p className="mt-1 text-muted-foreground">
          {t(size ? "file.misfit.size" : "file.misfit.resolution", {
            file: sides(misfit.file),
            printer: sides(misfit.printer),
          })}
        </p>
      </div>
    </div>
  );
}
