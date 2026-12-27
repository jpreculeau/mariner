import { useI18n } from "@/lib/i18n";

/** Why there is nothing to press, for a printer that is only watched. */
export function OnlyWatched() {
  const { t } = useI18n();
  return (
    <p className="rounded-lg border bg-card p-4 text-sm text-muted-foreground">
      {t("watched.text")}
    </p>
  );
}
