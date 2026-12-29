import { useQuery } from "@tanstack/react-query";
import { FileWarnings } from "@/components/FileWarnings";
import { Thumbnail } from "@/components/Thumbnail";
import { Button } from "@/components/ui/button";
import { useGoneThrough } from "@/hooks/use-gone-through";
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
  const queryKey = ["fileDetails", file.path, file.last_modified];
  const { data: details } = useQuery({
    queryKey,
    queryFn: () => api.fileDetails(file.path),
  });
  useGoneThrough(queryKey, details);
  const resin = details && resinOf(details, lang);
  return (
    <section aria-labelledby="received-file" className="card overflow-hidden">
      <Thumbnail
        file={file}
        large
        className="card-lit h-[min(28vh,18rem)] w-full rounded-none p-3"
      />
      <div className="grid gap-4 p-4.5">
        <div>
          <p className="text-sm text-muted-foreground">
            {t("received.at", { time: clock(file.last_modified ?? 0) })}
          </p>
          <h2
            id="received-file"
            className="text-2xl leading-snug [overflow-wrap:anywhere]"
          >
            {file.filename}
          </h2>
          <dl className="mt-1 flex flex-wrap gap-x-5 gap-y-1">
            {!!file.print_time_secs && (
              <Figure
                label={t("file.endsAt")}
                value={clock(
                  Math.round(Date.now() / 1000) +
                    (file.expected_secs ?? file.print_time_secs),
                )}
              />
            )}
            {resin && <Figure label={t("file.resin")} value={resin} />}
          </dl>
        </div>
        {/* There before it has anything to say, so that it is read out. */}
        <div role="status" className="grid gap-2 empty:absolute">
          {details && <FileWarnings details={details} />}
        </div>
        <div className="grid gap-1">
          <Button size="lg" onClick={() => onPrint(file)}>
            {t("received.print")}
          </Button>
          <Button variant="ghost" onClick={() => onDetails(file)}>
            {t("received.details")}
          </Button>
        </div>
      </div>
    </section>
  );
}

function Figure({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex gap-1.5">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="font-semibold">{value}</dd>
    </div>
  );
}
