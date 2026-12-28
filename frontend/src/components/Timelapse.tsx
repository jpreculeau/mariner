import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { PROBLEMS } from "@/lib/cameras";
import { api, type CameraSettings, type TimelapseProblem } from "@/lib/api";
import { ErrorLine } from "@/components/WhatToDo";
import { saidByThePage } from "@/lib/errors";
import { useI18n, type TextKey } from "@/lib/i18n";

const FIELD =
  "flex h-11 w-full rounded-lg border border-input bg-background px-4 py-1 text-base ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

const WRONG: Record<TimelapseProblem, TextKey> = {
  ...PROBLEMS,
  no_room: "timelapse.problem.no_room",
  no_video_tool: "timelapse.problem.no_video_tool",
  no_video: "timelapse.problem.no_video",
};

/** Which camera takes the pictures of a timelapse, if any, and how long the
 * video is to be. Drawn anew when the cameras change. */
export function Timelapse({ cameras }: { cameras: CameraSettings["cameras"] }) {
  const { t, lang } = useI18n();
  const queryClient = useQueryClient();
  const key = ["timelapse", ...cameras.map((camera) => camera.id)];
  const { data } = useQuery({
    queryKey: key,
    queryFn: () => api.timelapse(),
    staleTime: 0,
  });
  // What was changed and not saved yet.
  const [chosen, setChosen] = useState<string | null>(null);
  const [typed, setTyped] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const underWay = useRef(false);
  const [outcome, setOutcome] = useState<{ failure: unknown } | "saved" | null>(
    null,
  );
  if (!data) return null;

  const camera = chosen ?? data.camera ?? "";
  // Switched off, the length does not show: what was typed there is nothing.
  const secs = (camera ? typed : null) ?? String(data.secs);
  const valid =
    /^\d+$/.test(secs) &&
    Number(secs) >= data.shortest_secs &&
    Number(secs) <= data.longest_secs;

  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (underWay.current || !valid) return;
    underWay.current = true;
    setBusy(true);
    setOutcome(null);
    try {
      const saved = await api.saveTimelapse({
        camera: camera || null,
        secs: Number(secs),
      });
      queryClient.setQueryData(key, saved);
      setChosen(null);
      setTyped(null);
      setOutcome("saved");
    } catch (failure) {
      if (!saidByThePage(failure)) setOutcome({ failure });
    } finally {
      underWay.current = false;
      setBusy(false);
    }
  };

  const problem = !data.can_be_made ? "no_video_tool" : data.problem;
  return (
    <form
      noValidate
      onSubmit={save}
      aria-labelledby="timelapse-title"
      className="grid gap-4 border-t pt-4"
    >
      <h3 id="timelapse-title" className="text-base font-semibold">
        {t("timelapse.title")}
      </h3>
      <p className="text-base leading-relaxed text-muted-foreground">
        {t("timelapse.intro")}
      </p>
      {!data.prints_followed && (
        <p className="text-base leading-relaxed">
          {t("timelapse.notFollowed")}
        </p>
      )}
      <div className="grid gap-1.5">
        <label htmlFor="timelapse-camera" className="text-sm font-medium">
          {t("timelapse.camera")}
        </label>
        <select
          id="timelapse-camera"
          value={camera}
          onChange={(event) => setChosen(event.target.value)}
          className={FIELD}
        >
          <option value="">{t("timelapse.none")}</option>
          {cameras.map((one) => (
            <option key={one.id} value={one.id}>
              {one.name}
            </option>
          ))}
        </select>
      </div>
      {camera && (
        <div className="grid gap-1.5">
          <label htmlFor="timelapse-secs" className="text-sm font-medium">
            {t("timelapse.secs")}
          </label>
          <input
            id="timelapse-secs"
            type="text"
            inputMode="numeric"
            autoComplete="off"
            value={secs}
            aria-invalid={!valid}
            aria-describedby="timelapse-secs-hint"
            onChange={(event) => setTyped(event.target.value.trim())}
            className={FIELD}
          />
          <p
            id="timelapse-secs-hint"
            className={`text-sm leading-relaxed ${valid ? "text-muted-foreground" : "text-danger"}`}
          >
            {t("timelapse.secs.hint", {
              least: data.shortest_secs,
              most: data.longest_secs,
            })}
          </p>
        </div>
      )}
      {/* Always there, for what comes into it to be read out. */}
      <div aria-live="polite" className="empty:absolute">
        {data.camera && problem && (
          <p className="text-base leading-relaxed text-danger">
            {t(WRONG[problem] ?? PROBLEMS.failed)}
          </p>
        )}
      </div>
      <Button
        type="submit"
        className="justify-self-start"
        aria-disabled={busy || !valid}
      >
        {t("timelapse.save")}
      </Button>
      {outcome && (
        <p
          role={outcome === "saved" ? "status" : "alert"}
          className={`text-base leading-relaxed ${outcome === "saved" ? "" : "text-danger"}`}
        >
          {outcome === "saved" ? (
            t("timelapse.saved")
          ) : (
            <ErrorLine error={outcome.failure} />
          )}
        </p>
      )}
    </form>
  );
}
