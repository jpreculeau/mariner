import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { api, type LastPrint } from "@/lib/api";
import { ErrorLine } from "@/components/WhatToDo";
import { saidByThePage } from "@/lib/errors";
import { useI18n } from "@/lib/i18n";

/** The timelapse of a print: fetched when it is asked for, then played and
 * offered to be kept. Nothing where there is none. */
export function TimelapseVideo({ print }: { print: LastPrint }) {
  const { t, lang } = useI18n();
  const [url, setUrl] = useState<string | null>(null);
  const [failure, setFailure] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const underWay = useRef(false);
  const here = useRef(true);
  const player = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    here.current = true;
    return () => {
      here.current = false;
    };
  }, []);
  useEffect(() => {
    if (!url) return;
    // The button that was pressed is gone.
    player.current?.focus();
    return () => URL.revokeObjectURL(url);
  }, [url]);

  const id = print.timelapse;
  if (!id) return null;

  const fetchIt = async () => {
    if (underWay.current) return;
    underWay.current = true;
    setBusy(true);
    setFailure(null);
    try {
      const video = await api.timelapseVideo(id);
      if (here.current) setUrl(URL.createObjectURL(video));
    } catch (error) {
      if (!saidByThePage(error)) setFailure(error);
    } finally {
      underWay.current = false;
      setBusy(false);
    }
  };

  if (url) {
    const name = print.filename.replace(/^.*\//, "").replace(/\.[^.]*$/, "");
    return (
      <div className="mt-3 max-w-xl">
        <video
          ref={player}
          src={url}
          controls
          autoPlay
          muted
          playsInline
          tabIndex={0}
          aria-label={t("timelapse.video", { name: print.filename })}
          className="w-full rounded-md border bg-muted"
        />
        <a
          href={url}
          download={`${name}.mp4`}
          className="mt-2 inline-block text-sm underline underline-offset-4"
        >
          {t("timelapse.download")}
        </a>
      </div>
    );
  }
  return (
    <div className="mt-3">
      <Button
        variant="secondary"
        size="sm"
        aria-disabled={busy}
        aria-label={
          busy ? undefined : t("timelapse.see.of", { name: print.filename })
        }
        onClick={fetchIt}
      >
        {t(busy ? "timelapse.fetching" : "timelapse.see")}
      </Button>
      <span role="status" className="sr-only">
        {busy && t("timelapse.fetching")}
      </span>
      {failure !== null && (
        <p role="alert" className="mt-2 text-sm text-danger">
          <ErrorLine error={failure} />
        </p>
      )}
    </div>
  );
}
