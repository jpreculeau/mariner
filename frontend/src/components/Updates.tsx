import { useRef, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { api, type Updates as UpdatesNow } from "@/lib/api";
import { ErrorLine } from "@/components/WhatToDo";
import { saidByThePage } from "@/lib/errors";
import { useI18n, type TextKey } from "@/lib/i18n";
import { en } from "@/lib/i18n/en";

const KEY = ["updates"];
const EVERY_MS = 3000;
const RELEASES = "https://github.com/jpreculeau/meepearl/releases/tag/v";

/** How the last update ended, in words, if there is something to say. */
function ending(phase: string | null): TextKey | null {
  for (const key of [`updates.${phase}`, `error.update_${phase}`]) {
    if (phase && key in en) return key as TextKey;
  }
  return null;
}

/** The version of Meepearl and its update; nothing where it cannot be made. */
export function Updates({
  around,
}: {
  around: (shown: ReactNode) => ReactNode;
}) {
  const { t, lang } = useI18n();
  const queryClient = useQueryClient();
  const { data } = useQuery({
    queryKey: KEY,
    queryFn: () => api.updates(),
    refetchInterval: (query) =>
      query.state.data?.under_way ? EVERY_MS : false,
  });
  const [found, setFound] = useState<string | null | undefined>(undefined);
  const [wrong, setWrong] = useState<ReactNode>(null);
  const [busy, setBusy] = useState(false);
  const pressed = useRef(false);

  const once = async (what: () => Promise<void>) => {
    if (pressed.current) return;
    pressed.current = true;
    setBusy(true);
    setWrong(null);
    try {
      await what();
    } catch (failure) {
      if (!saidByThePage(failure)) setWrong(<ErrorLine error={failure} />);
    } finally {
      pressed.current = false;
      setBusy(false);
    }
  };
  const look = () =>
    once(async () => {
      setFound(undefined);
      setFound((await api.lookForUpdate()).available);
    });
  const install = () =>
    once(async () => {
      const now = await api.installUpdate();
      setFound(undefined);
      queryClient.setQueryData<UpdatesNow>(KEY, now);
    });

  if (!data?.possible) return null;
  const underWay = data.under_way;
  const ended = underWay || found !== undefined ? null : ending(data.phase);

  return around(
    <>
      <div role="status" className="grid gap-1 empty:hidden">
        {underWay && <p>{t("updates.under_way")}</p>}
        {ended && <p>{t(ended, { version: data.version ?? "" })}</p>}
        {!underWay && found === null && <p>{t("updates.looked")}</p>}
        {!underWay && found && (
          <p className="font-medium">
            {t("updates.available", { version: found })}
          </p>
        )}
      </div>
      {!underWay && found && (
        <>
          <p className="max-w-prose text-sm text-muted-foreground">
            {t("updates.what")}
          </p>
          <div className="flex flex-wrap items-center gap-3">
            <Button onClick={install} aria-disabled={busy}>
              {t("updates.install")}
            </Button>
            <Button asChild variant="link">
              <a href={RELEASES + found} target="_blank" rel="noreferrer">
                {t("updates.news")}
              </a>
            </Button>
          </div>
        </>
      )}
      {!underWay && !found && (
        <Button variant="secondary" onClick={look} aria-disabled={busy}>
          {t("updates.check")}
        </Button>
      )}
      {wrong && (
        <p role="alert" className="text-sm text-danger">
          {wrong}
        </p>
      )}
    </>,
  );
}
