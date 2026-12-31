import { EyeOff, Loader2 } from "lucide-react";
import { WhatToDo } from "@/components/WhatToDo";
import { Button } from "@/components/ui/button";
import { useCameras } from "@/hooks/use-cameras";
import { useSeen } from "@/hooks/use-seen";
import { api, type NotGrowing } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { PICTURES } from "@/lib/cameras";

/** That the camera no longer sees the print growing, until read. */
export function GrowthNotice({
  stopped,
  underWay,
}: {
  stopped?: NotGrowing;
  /** The print it was seen in is not over. */
  underWay: boolean;
}) {
  const { t, clock } = useI18n();
  const { seen, saying } = useSeen(api.growthSeen);
  const { data } = useCameras(Boolean(stopped));
  return (
    // There before it has anything to say, so that it is read out; and taking
    // no room until then.
    <div role="status" className="empty:absolute">
      {stopped && (
        <div className="card flex gap-3 p-4.5">
          <EyeOff
            className="mt-0.5 h-5 w-5 shrink-0 text-warning"
            aria-hidden
          />
          <div className="min-w-0 [overflow-wrap:anywhere]">
            <h2 className="text-lg font-semibold leading-snug">
              {t(underWay ? "growth.title.now" : "growth.title.last")}
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">{stopped.file}</p>
            <p className="mt-2 leading-relaxed">
              {t("growth.since", { time: clock(stopped.since) })}
            </p>
            <p className="mt-2 leading-relaxed">
              {t(underWay ? "growth.do.now" : "growth.do.last")}{" "}
              <WhatToDo at="cameras.help-not-growing" />
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
              <Button
                variant="secondary"
                className="gap-2"
                aria-disabled={saying}
                onClick={() => seen(stopped.id)}
              >
                {saying && (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                )}
                {t("growth.seen")}
              </Button>
              {Boolean(data?.cameras.length) && (
                <a
                  href={`#${PICTURES}`}
                  className="rounded-sm font-semibold text-signal-ink underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {t("growth.picture")}
                </a>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
