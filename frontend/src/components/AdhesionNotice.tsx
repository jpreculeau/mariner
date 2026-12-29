import { Eye, TriangleAlert } from "lucide-react";
import type { AdhesionCheck } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { isToBeSeen } from "@/lib/prints";

/** The question, first of the page, with the two answers just under it. */
export function AdhesionQuestion({ check }: { check?: AdhesionCheck | null }) {
  const { t } = useI18n();
  return (
    // There before it has anything to say, so that it is read out; and taking
    // no room until then.
    <div role="status" className="empty:absolute">
      {isToBeSeen(check) && (
        <p className="card card-lit flex items-center gap-3 border-2 border-signal-ink p-4.5 text-xl font-semibold leading-snug">
          <Eye className="h-6 w-6 shrink-0 text-signal-ink" aria-hidden />
          {t("adhesion.paused")}
        </p>
      )}
    </div>
  );
}

/** What the question is about, under its answers. */
export function AdhesionExplained({ fileName }: { fileName: string }) {
  const { t } = useI18n();
  return (
    <div className="card p-4.5">
      <p className="leading-relaxed">{t("adhesion.paused.text")}</p>
      <p className="mt-2 text-sm text-muted-foreground [overflow-wrap:anywhere]">
        {fileName}
      </p>
    </div>
  );
}

/** How far the check of a print's adhesion has come, before and after it. */
export function AdhesionNotice({ check }: { check?: AdhesionCheck | null }) {
  const { t } = useI18n();
  const wrong = check?.progress === "missed" || check?.progress === "failed";
  return (
    <div role="status">
      {check && check.progress !== "paused" && (
        <p className="mt-3 flex gap-2 text-sm leading-relaxed text-muted-foreground">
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
      )}
    </div>
  );
}
