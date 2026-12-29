import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ErrorLine } from "@/components/WhatToDo";
import { api, type HomeKitLink } from "@/lib/api";
import { useAccess } from "@/lib/access";
import { saidByThePage } from "@/lib/errors";
import { useI18n } from "@/lib/i18n";

const KEY = ["homekit"];

/** The printer in Apple's Home, from the local network alone. */
export function HomeKit() {
  const { t, lang } = useI18n();
  const { fromInternet } = useAccess();
  const queryClient = useQueryClient();
  const { data, error, refetch } = useQuery({
    queryKey: KEY,
    queryFn: () => api.homeKit(),
    enabled: !fromInternet,
    staleTime: 0,
    // Until it is there, then until the iPhone is paired.
    refetchInterval: ({ state }) =>
      state.data?.enabled && !state.data.paired ? 2000 : false,
  });
  const [asks, setAsks] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<unknown>(null);
  // The button that was pressed goes with what it changed.
  const place = useRef<HTMLParagraphElement>(null);
  const [goesThere, setGoesThere] = useState(0);
  useEffect(() => {
    if (goesThere) place.current?.focus();
  }, [goesThere]);

  if (fromInternet)
    return (
      <p className="text-base leading-relaxed">{t("homekit.localOnly")}</p>
    );
  if (!data) {
    if (!error || saidByThePage(error)) return null;
    return (
      <div className="grid justify-items-start gap-3">
        <p role="alert" className="text-base text-danger">
          <ErrorLine error={error} />
        </p>
        <Button variant="secondary" onClick={() => refetch()}>
          {t("files.error.retry")}
        </Button>
      </div>
    );
  }

  if (!data.possible)
    return (
      <p className="text-base leading-relaxed">{t("homekit.notPossible")}</p>
    );

  const change = async (enabled: boolean) => {
    if (busy) return;
    setBusy(true);
    setFailure(null);
    try {
      const kept = await api.saveHomeKit(enabled, lang);
      queryClient.setQueryData<HomeKitLink>(KEY, kept);
      setGoesThere((times) => times + 1);
    } catch (wrong) {
      if (!saidByThePage(wrong)) setFailure(wrong);
    } finally {
      setBusy(false);
      setAsks(false);
    }
  };

  return (
    <div className="grid gap-4">
      <p
        ref={place}
        tabIndex={-1}
        className="text-base leading-relaxed text-muted-foreground focus:outline-none"
      >
        {t("homekit.intro")}
      </p>
      <div role="status" className="grid gap-4 text-base leading-relaxed">
        {data.enabled &&
          (data.problem ? (
            <p>{t("homekit.problem")}</p>
          ) : data.paired ? (
            <p>{t("homekit.paired")}</p>
          ) : data.code ? (
            <>
              <p>{t("homekit.code")}</p>
              <p className="font-display text-3xl font-semibold tabular-nums tracking-wider">
                {data.code}
              </p>
              <p className="text-sm text-muted-foreground">
                {t("homekit.code.hint")}
              </p>
            </>
          ) : (
            <p>{t("homekit.starting")}</p>
          ))}
        {data.enabled && !data.prints_followed && (
          <p>{t("homekit.notFollowed")}</p>
        )}
      </div>
      {failure !== null && (
        <p role="alert" className="text-base text-danger">
          <ErrorLine error={failure} />
        </p>
      )}
      <div>
        {data.enabled ? (
          <Button
            variant="danger"
            aria-disabled={busy}
            onClick={() =>
              data.paired === false ? change(false) : setAsks(true)
            }
          >
            {t("homekit.remove")}
          </Button>
        ) : (
          <Button
            variant="secondary"
            aria-disabled={busy}
            onClick={() => change(true)}
          >
            {t("homekit.setUp")}
          </Button>
        )}
      </div>
      <Dialog open={asks} onOpenChange={setAsks}>
        <DialogContent
          className="sm:max-w-md"
          onCloseAutoFocus={(event) => {
            // The button that opened it may have gone with the link.
            event.preventDefault();
            place.current?.focus();
          }}
        >
          <DialogHeader>
            <DialogTitle>{t("homekit.remove.title")}</DialogTitle>
            <DialogDescription className="text-base leading-relaxed">
              {t("homekit.remove.text")}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              variant="secondary"
              autoFocus
              onClick={() => setAsks(false)}
            >
              {t("common.cancel")}
            </Button>
            <Button
              variant="destructive"
              aria-disabled={busy}
              onClick={() => change(false)}
            >
              {t("homekit.remove")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
