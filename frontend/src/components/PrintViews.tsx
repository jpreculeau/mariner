import { useState, type ReactNode } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useCameraPicture, usePictureUrl } from "@/hooks/use-camera-picture";
import { useCameras } from "@/hooks/use-cameras";
import { api, ApiError, type CameraNow } from "@/lib/api";
import { WhatToDo } from "@/components/WhatToDo";
import { PICTURES, PROBLEMS } from "@/lib/cameras";
import { formatMoment, useI18n } from "@/lib/i18n";
import { formatCount } from "@/lib/i18n/core";
import { remember, remembered } from "@/lib/storage";
import { cn } from "@/lib/utils";

const CHOSEN = "meepearl.printView";
// Meepearl rests after a layer it drew: this is about as long.
const ASK_AGAIN_MS = 3000;

interface PrintViewsProps {
  fileName: string;
  layer: number;
}

/** One way to look at the print. */
interface View {
  id: string;
  name: string;
  /** Drawn large, with what it is under it, or small, with its name alone. */
  draw: (large: boolean) => ReactNode;
}

function Said({ large, children }: { large: boolean; children: ReactNode }) {
  return large ? (
    <p className="max-w-prose p-4 text-center text-base leading-relaxed">
      {children}
    </p>
  ) : null;
}

const PICTURE = "max-h-full max-w-full object-contain";
const FITTED = "max-h-[min(40vh,28rem)] max-w-full rounded-lg object-contain";

function Frame({
  large,
  fitted = false,
  caption,
  children,
}: {
  large: boolean;
  /** As high as the picture; else always the same, for nothing to jump. */
  fitted?: boolean;
  caption?: ReactNode;
  children: ReactNode;
}) {
  // Of a button when small, where only words and pictures go.
  const box = (
    <span
      className={cn(
        "flex w-full items-center justify-center overflow-hidden bg-muted",
        large ? "rounded-lg" : "h-16 rounded-sm p-1",
        large && !fitted && "h-[min(40vh,28rem)] p-2",
      )}
    >
      {children}
    </span>
  );
  if (!large) return box;
  return (
    <figure className="min-w-0">
      {box}
      <figcaption className="mt-3 px-2 text-sm leading-relaxed text-muted-foreground">
        {caption}
      </figcaption>
    </figure>
  );
}

function CameraView({ camera, large }: { camera: CameraNow; large: boolean }) {
  const { t, lang } = useI18n();
  const { name, problem } = camera;
  const picture = useCameraPicture(camera);
  return (
    <Frame
      large={large}
      caption={
        <>
          <span className="break-words font-medium text-foreground">
            {name}
          </span>
          {picture && (
            <>
              {" "}
              {t("cameras.takenAt", { date: formatMoment(lang, picture.at) })}
            </>
          )}
        </>
      }
    >
      {picture ? (
        <img
          src={picture.url}
          alt={large ? t("cameras.picture", { name }) : ""}
          className={PICTURE}
        />
      ) : (
        <Said large={large}>
          {t(
            problem ? (PROBLEMS[problem] ?? PROBLEMS.failed) : "cameras.taking",
          )}{" "}
          {problem && <WhatToDo at="cameras.help-no-picture" />}
        </Said>
      )}
    </Frame>
  );
}

function LayerView({
  fileName,
  layer,
  large,
}: PrintViewsProps & { large: boolean }) {
  const { t, lang } = useI18n();
  const { data, error } = useQuery({
    queryKey: ["layer-picture", fileName, layer],
    queryFn: async () => ({
      picture: await api.layerPicture(fileName, layer),
      layer,
      fileName,
    }),
    enabled: layer > 0,
    // The one before stays until the next is there, and is then let go.
    placeholderData: keepPreviousData,
    gcTime: 0,
    staleTime: Infinity,
    retry: (failures, failure) =>
      failures < 10 &&
      failure instanceof ApiError &&
      failure.code === "layer_later",
    retryDelay: ASK_AGAIN_MS,
  });
  const drawn = data?.fileName === fileName ? data : undefined;
  const url = usePictureUrl(drawn?.picture);
  const shown = url && drawn && !error;
  return (
    <Frame
      large={large}
      fitted={Boolean(shown)}
      caption={
        shown
          ? t("views.layer.caption", { layer: formatCount(lang, drawn.layer) })
          : undefined
      }
    >
      {shown ? (
        <img
          src={url}
          alt={
            large
              ? t("views.layer.alt", { layer: formatCount(lang, drawn.layer) })
              : ""
          }
          className={large ? FITTED : PICTURE}
        />
      ) : (
        <Said large={large}>
          {t(error ? "views.layer.none" : "views.layer.coming")}
        </Said>
      )}
    </Frame>
  );
}

/**
 * The print under way, seen by the cameras and by its layer: one large, the
 * others small, which a press puts in its place. The browser keeps which.
 */
export function PrintViews({ fileName, layer }: PrintViewsProps) {
  const { t } = useI18n();
  const { data } = useCameras();
  const [chosen, setChosen] = useState(() => remembered(CHOSEN));

  const views: View[] = [
    ...(data?.cameras ?? []).map((camera) => ({
      id: `camera:${camera.id}`,
      name: camera.name,
      draw: (large: boolean) => <CameraView camera={camera} large={large} />,
    })),
    // Only the layers of these are read.
    ...(/\.(ctb|goo)$/i.test(fileName)
      ? [
          {
            id: "layer",
            name: t("views.layer"),
            draw: (large: boolean) => (
              <LayerView fileName={fileName} layer={layer} large={large} />
            ),
          },
        ]
      : []),
  ];
  if (!views.length) return null;
  const main = views.find(({ id }) => id === chosen) ?? views[0];

  return (
    <section id={PICTURES} aria-label={t("views.title")} className="card p-3">
      <div key={main.id}>{main.draw(true)}</div>
      {views.length > 1 && (
        // All of them, the large one too: none moves under the finger, and
        // focus stays on the one pressed.
        <ul className="mt-3 flex flex-wrap gap-2 px-1">
          {views.map(({ id, name, draw }) => (
            <li key={id} className="w-24 min-w-0">
              <button
                type="button"
                aria-pressed={id === main.id}
                onClick={() => {
                  setChosen(id);
                  remember(CHOSEN, id);
                }}
                className="w-full rounded-md border-2 border-transparent p-1 text-center text-sm text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-card aria-pressed:bg-secondary aria-pressed:font-semibold aria-pressed:text-foreground"
              >
                {draw(false)}
                <span className="mt-1 block truncate">{name}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
