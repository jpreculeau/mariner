import { Eye, TriangleAlert } from "lucide-react";
import type { AdhesionCheck } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

/**
 * How far the check of a print's adhesion has come. What it asks of the
 * reader, to go and look, stands out; the rest is only said.
 */
export function AdhesionNotice({ check }: { check?: AdhesionCheck | null }) {
  const { t } = useI18n();
  const wrong = check?.progress === "missed" || check?.progress === "failed";
  return (
    // There before it has anything to say, so that it is read out.
    <div role="status" className="[&>*]:mt-6">
      {check?.progress === "paused" ? (
        <div className="flex gap-3 rounded-lg border border-signal-ink bg-card p-4">
          <Eye className="h-6 w-6 shrink-0 text-signal-ink" aria-hidden />
          <div className="min-w-0">
            <p className="font-semibold">{t("adhesion.paused")}</p>
            <p className="mt-1 text-base leading-relaxed text-muted-foreground">
              {t("adhesion.paused.text")}
            </p>
          </div>
        </div>
      ) : (
        check && (
          <p className="flex gap-2 text-sm leading-relaxed text-muted-foreground">
            {wrong ? (
              <TriangleAlert
                className="h-5 w-5 shrink-0 text-danger"
                aria-hidden
              />
            ) : (
              <Eye className="h-5 w-5 shrink-0" aria-hidden />
            )}
            {t(`adhesion.${check.progress}`, {
              layer: `${check.pause_at ?? ""}`,
            })}
          </p>
        )
      )}
    </div>
  );
}
