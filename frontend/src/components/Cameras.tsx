import { Fragment, useRef, useState } from "react";
import type { FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { CameraPicture } from "@/components/CameraPictures";
import { Growth } from "@/components/Growth";
import { Timelapse } from "@/components/Timelapse";
import { CAMERAS_KEY, useCameras } from "@/hooks/use-cameras";
import { api, type CameraSettings } from "@/lib/api";
import { useAccess } from "@/lib/access";
import { ErrorLine } from "@/components/WhatToDo";
import { saidByThePage } from "@/lib/errors";
import { useI18n, type TextKey } from "@/lib/i18n";

const KEY = ["camera-settings"];
const FIELD =
  "flex h-11 w-full rounded-lg border border-input bg-background px-4 py-1 text-base ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";
const TICK =
  "mt-1 h-5 w-5 shrink-0 accent-signal-ink ring-offset-card focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2";
const EMPTY = { name: "", address: "", number: "0", upsideDown: false };

/** The cameras: added and removed, each with what it sees now. */
export function Cameras() {
  const { t, lang } = useI18n();
  const { fromInternet } = useAccess();
  const queryClient = useQueryClient();
  const { data, error, refetch } = useQuery({
    queryKey: KEY,
    queryFn: () => api.cameraSettings(),
    enabled: !fromInternet,
    staleTime: 0,
  });
  const now = useCameras(!fromInternet && Boolean(data?.cameras.length));
  const [kind, setKind] = useState<"network" | "ribbon">("network");
  const [typed, setTyped] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const underWay = useRef(false);
  const heading = useRef<HTMLParagraphElement>(null);
  // What came of the last thing asked; `said` has it announced anew.
  const [outcome, setOutcome] = useState<{
    text: TextKey | { failure: unknown };
    wrong: boolean;
    said: number;
  } | null>(null);
  const said = useRef(0);
  const tell = (text: TextKey | { failure: unknown }, wrong: boolean) =>
    setOutcome({ text, wrong, said: ++said.current });

  const carryOut = async (
    act: () => Promise<CameraSettings>,
    done: TextKey,
  ): Promise<CameraSettings | null> => {
    if (underWay.current) return null;
    underWay.current = true;
    setBusy(true);
    setOutcome(null);
    try {
      const settings = await act();
      queryClient.setQueryData(KEY, settings);
      queryClient.invalidateQueries({ queryKey: CAMERAS_KEY });
      tell(done, false);
      return settings;
    } catch (failure) {
      if (!saidByThePage(failure)) tell({ failure }, true);
      return null;
    } finally {
      underWay.current = false;
      setBusy(false);
    }
  };

  const add = async (event: FormEvent) => {
    event.preventDefault();
    const { name, address, number, upsideDown } = typed;
    if (!name.trim() || (kind === "network" && !address.trim())) {
      tell("cameras.incomplete", true);
      return;
    }
    const added = await carryOut(
      () =>
        api.addCamera(
          kind === "network"
            ? { name, kind, address }
            : { name, kind, number: Number(number), upside_down: upsideDown },
        ),
      "cameras.added",
    );
    if (!added) return;
    setTyped(EMPTY);
    // The form goes once there is no room for another.
    if (added.cameras.length >= added.most) heading.current?.focus();
  };

  const remove = async (id: string) => {
    const removed = await carryOut(
      () => api.removeCamera(id),
      "cameras.removed",
    );
    // The button goes with the camera it removed.
    if (removed) heading.current?.focus();
  };

  if (fromInternet) {
    return (
      <p className="text-base leading-relaxed">{t("cameras.localOnly")}</p>
    );
  }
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

  const input = (
    field: "name" | "address",
    label: TextKey,
    hint: TextKey,
    most: number,
  ) => (
    <div className="grid gap-1.5">
      <label htmlFor={`camera-${field}`} className="text-sm font-medium">
        {t(label)}
      </label>
      <input
        id={`camera-${field}`}
        type="text"
        autoComplete="off"
        autoCapitalize={field === "address" ? "none" : undefined}
        spellCheck={false}
        maxLength={most}
        value={typed[field]}
        aria-describedby={`camera-${field}-hint`}
        onChange={(event) => {
          const { value } = event.target;
          setTyped((before) => ({ ...before, [field]: value }));
        }}
        className={FIELD}
      />
      <p
        id={`camera-${field}-hint`}
        className="text-sm leading-relaxed text-muted-foreground"
      >
        {t(hint)}
      </p>
    </div>
  );

  return (
    <div className="grid gap-4">
      <p
        ref={heading}
        tabIndex={-1}
        className="text-base leading-relaxed text-muted-foreground focus-visible:outline-none"
      >
        {t("cameras.intro")}
      </p>
      {data.cameras.length > 0 && (
        <ul className="grid gap-6">
          {data.cameras.map((camera) => (
            <li key={camera.id} className="grid max-w-md gap-2">
              <CameraPicture
                camera={
                  now.data?.cameras.find((one) => one.id === camera.id) ?? {
                    id: camera.id,
                    name: camera.name,
                    taken_at: null,
                    problem: null,
                  }
                }
              />
              <p className="break-all text-sm text-muted-foreground">
                {camera.kind === "network"
                  ? camera.address + (camera.address_cut ? "?…" : "")
                  : t("cameras.onRibbon", { number: camera.number })}
              </p>
              <Button
                type="button"
                variant="secondary"
                className="h-auto min-h-11 max-w-full justify-self-start whitespace-normal [overflow-wrap:anywhere]"
                aria-disabled={busy}
                onClick={() => remove(camera.id)}
              >
                {t("cameras.remove", { name: camera.name })}
              </Button>
            </li>
          ))}
        </ul>
      )}
      {data.cameras.length < data.most && (
        <form noValidate onSubmit={add} className="grid gap-4">
          <fieldset className="grid gap-2">
            <legend className="mb-2 text-sm font-medium">
              {t("cameras.kind")}
            </legend>
            {(["network", "ribbon"] as const).map((one) => (
              <label
                key={one}
                className="flex items-start gap-3 text-base leading-relaxed"
              >
                <input
                  type="radio"
                  name="camera-kind"
                  checked={kind === one}
                  onChange={() => setKind(one)}
                  className={TICK}
                />
                {t(`cameras.kind.${one}`)}
              </label>
            ))}
          </fieldset>
          {input("name", "cameras.name", "cameras.name.hint", 40)}
          {kind === "network" ? (
            input("address", "cameras.address", "cameras.address.hint", 1000)
          ) : (
            <>
              <div className="grid gap-1.5">
                <label htmlFor="camera-number" className="text-sm font-medium">
                  {t("cameras.number")}
                </label>
                <select
                  id="camera-number"
                  value={typed.number}
                  aria-describedby="camera-number-hint"
                  onChange={(event) => {
                    const { value } = event.target;
                    setTyped((before) => ({ ...before, number: value }));
                  }}
                  className={FIELD}
                >
                  {["0", "1", "2", "3"].map((one) => (
                    <option key={one}>{one}</option>
                  ))}
                </select>
                <p
                  id="camera-number-hint"
                  className="text-sm leading-relaxed text-muted-foreground"
                >
                  {t("cameras.number.hint")}
                </p>
              </div>
              <label className="flex items-start gap-3 text-base leading-relaxed">
                <input
                  type="checkbox"
                  checked={typed.upsideDown}
                  onChange={(event) => {
                    const { checked } = event.target;
                    setTyped((before) => ({ ...before, upsideDown: checked }));
                  }}
                  className={TICK}
                />
                {t("cameras.upsideDown")}
              </label>
            </>
          )}
          <Button
            type="submit"
            className="justify-self-start"
            aria-disabled={busy}
          >
            {t("cameras.add")}
          </Button>
        </form>
      )}
      {outcome && (
        <p
          key={outcome.said}
          role={outcome.wrong ? "alert" : "status"}
          className={`text-base leading-relaxed ${outcome.wrong ? "text-danger" : ""}`}
        >
          {typeof outcome.text === "string" ? (
            t(outcome.text)
          ) : (
            <ErrorLine error={outcome.text.failure} />
          )}
        </p>
      )}
      {data.cameras.length > 0 && (
        <Fragment key={data.cameras.map((camera) => camera.id).join()}>
          <Timelapse cameras={data.cameras} />
          <Growth cameras={data.cameras} />
        </Fragment>
      )}
    </div>
  );
}
