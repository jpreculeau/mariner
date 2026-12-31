import { useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Loader2, ZapOff } from "lucide-react";
import { WhatToDo } from "@/components/WhatToDo";
import { Button } from "@/components/ui/button";
import { toast } from "@/components/ui/sonner";
import { api, type SupplyWeakened } from "@/lib/api";
import { helpForError } from "@/lib/help";
import { errorText, saidByThePage } from "@/lib/errors";
import { useI18n } from "@/lib/i18n";

/** That the supply of Meepearl's computer weakened in a print, until read. */
export function SupplyNotice({
  weakened,
  underWay,
}: {
  weakened?: SupplyWeakened;
  /** The print it happened in is not over. */
  underWay: boolean;
}) {
  const { t, lang, clock } = useI18n();
  const queryClient = useQueryClient();
  const [saying, setSaying] = useState(false);
  // Known at once: two presses can come before the page is drawn again.
  const isSaying = useRef(false);

  const read = async (id: string) => {
    if (isSaying.current) return;
    isSaying.current = true;
    setSaying(true);
    try {
      await api.supplySeen(id);
    } catch (failure) {
      if (!saidByThePage(failure)) {
        toast.error(errorText(failure, t, lang), helpForError(failure));
      }
    } finally {
      await queryClient.invalidateQueries({ queryKey: ["printStatus"] });
      isSaying.current = false;
      setSaying(false);
    }
  };

  const when = (seen: SupplyWeakened) => {
    const least = seen.at_least ? ".least" : "";
    return seen.times === 1
      ? t(`supply.once${least}` as const, { time: clock(seen.first_at) })
      : t(`supply.many${least}` as const, {
          count: seen.times,
          first: clock(seen.first_at),
          last: clock(seen.last_at),
        });
  };

  return (
    // There before it has anything to say, so that it is read out; and taking
    // no room until then.
    <div role="status" className="empty:absolute">
      {weakened && (
        <div className="card flex gap-3 p-4.5">
          <ZapOff
            className="mt-0.5 h-5 w-5 shrink-0 text-warning"
            aria-hidden
          />
          <div className="min-w-0 [overflow-wrap:anywhere]">
            <h2 className="text-lg font-semibold leading-snug">
              {t(underWay ? "supply.title.now" : "supply.title.last")}
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">
              {weakened.file}
            </p>
            {/* Not read aloud again each time it is counted. */}
            <p className="mt-2 leading-relaxed" aria-live="off">
              {when(weakened)}
            </p>
            <p className="mt-2 leading-relaxed">{t("supply.risk")}</p>
            <p className="mt-2 leading-relaxed">
              {underWay && t("supply.wait")} {t("supply.do")}{" "}
              <WhatToDo at="troubleshooting.help-under-voltage" />
            </p>
            <Button
              variant="secondary"
              className="mt-3 gap-2"
              aria-disabled={saying}
              onClick={() => read(weakened.id)}
            >
              {saying && (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
              )}
              {t("waiting.read")}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
