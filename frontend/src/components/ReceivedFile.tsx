import { useQuery } from "@tanstack/react-query";
import { Play } from "lucide-react";
import { Thumbnail } from "@/components/Thumbnail";
import { Button } from "@/components/ui/button";
import { api, type FileEntry } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { resinOf } from "@/lib/prints";

/** On the dashboard: the file that was received, one press from its print. */
export function ReceivedFile({
  file,
  onPrint,
  onDetails,
}: {
  file: FileEntry;
  onPrint: (file: FileEntry) => void;
  onDetails: (file: FileEntry) => void;
}) {
  const { t, lang, clock } = useI18n();
  const { data: details } = useQuery({
    queryKey: ["fileDetails", file.path, file.last_modified],
    queryFn: () => api.fileDetails(file.path),
  });
  const resin = details && resinOf(details, lang);
  return (
    <section
      aria-labelledby="received-file"
      className="grid gap-4 rounded-lg border bg-card p-5"
    >
      <div>
        <p className="text-sm text-muted-foreground">
          {t("received.at", { time: clock(file.last_modified ?? 0) })}
        </p>
        <h2
          id="received-file"
          className="font-mono text-lg font-semibold [overflow-wrap:anywhere]"
        >
          {file.filename}
        </h2>
      </div>
      <Thumbnail file={file} className="h-[min(28vh,18rem)] w-full" />
      <dl className="grid grid-cols-2 gap-4">
        {!!file.print_time_secs && (
          <Figure
            label={t("file.endsAt")}
            value={clock(Math.round(Date.now() / 1000) + file.print_time_secs)}
          />
        )}
        {resin && <Figure label={t("file.resin")} value={resin} />}
      </dl>
      <div className="flex flex-wrap gap-3">
        <Button
          size="lg"
          className="flex-1 gap-2 text-base"
          onClick={() => onPrint(file)}
        >
          <Play className="h-4 w-4" aria-hidden />
          {t("received.print")}
        </Button>
        <Button size="lg" variant="outline" onClick={() => onDetails(file)}>
          {t("received.details")}
        </Button>
      </div>
    </section>
  );
}

function Figure({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="text-xl font-semibold">{value}</dd>
    </div>
  );
}
