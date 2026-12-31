import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Smartphone } from "lucide-react";
import { Button } from "@/components/ui/button";
import { toast } from "@/components/ui/sonner";
import { APPS_KEY, useApps } from "@/hooks/use-apps";
import { focusContent } from "@/hooks/use-focus-within";
import { api, type AppRequest, type AppsAnswer } from "@/lib/api";
import { errorText, saidByThePage } from "@/lib/errors";
import { helpForError } from "@/lib/help";
import { useI18n } from "@/lib/i18n";

/** The applications that ask to follow the prints, on whichever page is
 * shown: none has a key before somebody says yes here. */
export function AppRequests() {
  const { t, lang } = useI18n();
  const queryClient = useQueryClient();
  const { data } = useApps();
  const [busy, setBusy] = useState(false);
  const requests = data?.requests ?? [];

  const answer = async (request: AppRequest, allow: boolean) => {
    if (busy) return;
    setBusy(true);
    try {
      const now = await api.answerApp(request.id, allow);
      queryClient.setQueryData<AppsAnswer>(APPS_KEY, now);
      toast.success(
        t(allow ? "apps.request.allowed" : "apps.request.refused", {
          app: request.name,
        }),
      );
      // The button that was pressed goes with the question.
      focusContent();
    } catch (failure) {
      if (!saidByThePage(failure))
        toast.error(errorText(failure, t, lang), helpForError(failure));
      // It may no longer be asked.
      queryClient.invalidateQueries({ queryKey: APPS_KEY });
    } finally {
      setBusy(false);
    }
  };

  return (
    // There before it has anything to say, so that it is read out.
    <div role="status" className="container grid gap-3 empty:absolute">
      {requests.map((request) => (
        <section
          key={request.id}
          aria-labelledby={`app-${request.id}`}
          className="card card-lit mt-4 grid gap-3 border-2 border-signal-ink p-4.5"
        >
          <h2
            id={`app-${request.id}`}
            className="flex items-start gap-3 text-xl font-semibold leading-snug [overflow-wrap:anywhere]"
          >
            <Smartphone
              className="mt-0.5 h-6 w-6 shrink-0 text-signal-ink"
              aria-hidden
            />
            {t("apps.request", { app: request.name, address: request.from })}
          </h2>
          <p className="text-base leading-relaxed">{t("apps.request.text")}</p>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="secondary"
              aria-disabled={busy}
              onClick={() => answer(request, false)}
            >
              {t("apps.request.refuse")}
            </Button>
            <Button aria-disabled={busy} onClick={() => answer(request, true)}>
              {t("apps.request.allow")}
            </Button>
          </div>
        </section>
      ))}
    </div>
  );
}
