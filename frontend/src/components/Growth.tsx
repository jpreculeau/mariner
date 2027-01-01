import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { PROBLEMS } from "@/lib/cameras";
import { api, type CameraSettings, type NotWatched } from "@/lib/api";
import { ErrorLine, WhatToDo } from "@/components/WhatToDo";
import { saidByThePage } from "@/lib/errors";
import { useI18n, type TextKey } from "@/lib/i18n";

const FIELD =
  "flex h-11 w-full rounded-lg border border-input bg-background px-4 py-1 text-base ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

const WHY_NOT: Record<NotWatched, TextKey> = {
  ...PROBLEMS,
  no_video_tool: "growth.why.no_video_tool",
  late: "growth.why.late",
  low: "growth.why.low",
  no_height: "growth.why.no_height",
  no_lift: "growth.why.no_lift",
  layers: "growth.why.layers",
  short: "growth.why.short",
  not_read: "growth.why.not_read",
  dark: "growth.why.dark",
  changed: "growth.why.changed",
};

/** Which camera warns of a print that no longer grows, if any. Drawn anew when
 * the cameras change. */
export function Growth({ cameras }: { cameras: CameraSettings["cameras"] }) {
  const { t } = useI18n();
  const queryClient = useQueryClient();
  const key = ["growth", ...cameras.map((camera) => camera.id)];
  const { data } = useQuery({
    queryKey: key,
    queryFn: () => api.growth(),
    staleTime: 0,
    // What is said of the print under way changes with it.
    refetchInterval: 10_000,
  });
  // What was changed and not saved yet.
  const [chosen, setChosen] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const underWay = useRef(false);
  const [outcome, setOutcome] = useState<{ failure: unknown } | "saved" | null>(
    null,
  );
  if (!data) return null;

  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (underWay.current) return;
    underWay.current = true;
    setBusy(true);
    setOutcome(null);
    try {
      const saved = await api.saveGrowth((chosen ?? data.camera) || null);
      queryClient.setQueryData(key, saved);
      setChosen(null);
      setOutcome("saved");
    } catch (failure) {
      if (!saidByThePage(failure)) setOutcome({ failure });
    } finally {
      underWay.current = false;
      setBusy(false);
    }
  };

  const why = data.can_be_made ? data.why_not : "no_video_tool";
  return (
    <form
      noValidate
      onSubmit={save}
      aria-labelledby="growth-title"
      className="grid gap-4 border-t pt-4"
    >
      <h3 id="growth-title" className="text-base font-semibold">
        {t("growth.title")}
      </h3>
      <p className="text-base leading-relaxed text-muted-foreground">
        {t("growth.intro")} <WhatToDo at="screens.help-holds" />
      </p>
      {!data.prints_followed && (
        <p className="text-base leading-relaxed">{t("growth.notFollowed")}</p>
      )}
      <div className="grid gap-1.5">
        <label htmlFor="growth-camera" className="text-sm font-medium">
          {t("growth.camera")}
        </label>
        <select
          id="growth-camera"
          value={chosen ?? data.camera ?? ""}
          onChange={(event) => setChosen(event.target.value)}
          className={FIELD}
        >
          <option value="">{t("growth.none")}</option>
          {cameras.map((one) => (
            <option key={one.id} value={one.id}>
              {one.name}
            </option>
          ))}
        </select>
      </div>
      {/* Always there, for what comes into it to be read out. */}
      <div aria-live="polite" className="empty:absolute">
        {data.camera && (why || data.watching) && (
          <p className="text-base leading-relaxed">
            {why
              ? `${t("growth.cannot")} ${t(WHY_NOT[why] ?? PROBLEMS.failed)}`
              : t("growth.watching")}
          </p>
        )}
      </div>
      <Button type="submit" className="justify-self-start" aria-disabled={busy}>
        {t("growth.save")}
      </Button>
      {outcome && (
        <p
          role={outcome === "saved" ? "status" : "alert"}
          className={`text-base leading-relaxed ${outcome === "saved" ? "" : "text-danger"}`}
        >
          {outcome === "saved" ? (
            t("growth.saved")
          ) : (
            <ErrorLine error={outcome.failure} />
          )}
        </p>
      )}
    </form>
  );
}
