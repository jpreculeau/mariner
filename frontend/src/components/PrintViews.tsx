import { useState, type ReactNode } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useCameraPicture, usePictureUrl } from "@/hooks/use-camera-picture";
import { useCameras } from "@/hooks/use-cameras";
import { api, ApiError, type CameraNow } from "@/lib/api";
import { PROBLEMS } from "@/lib/cameras";
import { extentOfImage, type Extent } from "@/lib/extent";
import { formatMoment, useI18n } from "@/lib/i18n";
import { remember, remembered } from "@/lib/storage";
import { cn } from "@/lib/utils";

const CHOSEN = "mariner.printView";
// Mariner rests after a layer it drew: this is about as long.
const ASK_AGAIN_MS = 3000;

interface PrintViewsProps {
  fileName: string;
  layer: number;
  layers: number;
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

function Frame({
  large,
  caption,
  children,
}: {
  large: boolean;
  caption?: ReactNode;
  children: ReactNode;
}) {
  // Of a button when small, where only words and pictures go.
  const box = (
    <span
      className={cn(
        "flex items-center justify-center overflow-hidden rounded-md border bg-muted",
        large ? "h-[min(40vh,24rem)] w-full" : "h-16 w-full",
      )}
    >
      {children}
    </span>
  );
  if (!large) return box;
  return (
    <figure className="min-w-0">
      {box}
      <figcaption className="mt-2 text-sm leading-relaxed text-muted-foreground">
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
          )}
        </Said>
      )}
    </Frame>
  );
}

function LayerView({
  fileName,
  layer,
  large,
}: Omit<PrintViewsProps, "layers"> & { large: boolean }) {
  const { t } = useI18n();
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
      caption={
        shown ? t("views.layer.caption", { layer: drawn.layer }) : undefined
      }
    >
      {shown ? (
        <img
          src={url}
          alt={large ? t("views.layer.alt", { layer: drawn.layer }) : ""}
          className={PICTURE}
        />
      ) : (
        <Said large={large}>
          {t(error ? "views.layer.none" : "views.layer.coming")}
        </Said>
      )}
    </Frame>
  );
}

function ObjectView({
  fileName,
  layer,
  layers,
  large,
}: PrintViewsProps & { large: boolean }) {
  const { t } = useI18n();
  const [failed, setFailed] = useState(false);
  const [extent, setExtent] = useState<Extent | null>(null);
  const url = api.filePreviewUrl(fileName, 0);
  const done = layers > 0 ? Math.min(1, Math.max(0, layer / layers)) : 0;
  // From the top of the picture down to where the print has come.
  const above = extent
    ? extent.bottom - done * (extent.bottom - extent.top)
    : 1;
  return (
    <Frame
      large={large}
      caption={failed ? undefined : t("views.object.caption")}
    >
      {failed ? (
        <Said large={large}>{t("views.object.none")}</Said>
      ) : (
        <span className="relative flex h-full items-center">
          <img
            src={url}
            alt={large ? t("views.object.alt") : ""}
            className={cn(PICTURE, "opacity-30 grayscale")}
            onLoad={(event) => setExtent(extentOfImage(event.currentTarget))}
            onError={() => setFailed(true)}
          />
          <img
            src={url}
            alt=""
            data-reached={above.toFixed(3)}
            style={{ clipPath: `inset(${(above * 100).toFixed(1)}% 0 0 0)` }}
            className={cn(PICTURE, "absolute inset-0 m-auto")}
          />
        </span>
      )}
    </Frame>
  );
}

/**
 * The print under way, seen by the cameras, by its layer and by its object:
 * one large, the others small, which a press puts in its place. The browser
 * keeps which.
 */
export function PrintViews({ fileName, layer, layers }: PrintViewsProps) {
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
    ...(fileName.toLowerCase().endsWith(".ctb")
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
    ...(fileName
      ? [
          {
            id: "object",
            name: t("views.object"),
            draw: (large: boolean) => (
              <ObjectView
                key={fileName}
                fileName={fileName}
                layer={layer}
                layers={layers}
                large={large}
              />
            ),
          },
        ]
      : []),
  ];
  if (!views.length) return null;
  const main = views.find(({ id }) => id === chosen) ?? views[0];

  return (
    <section
      aria-label={t("views.title")}
      className="rounded-lg border bg-card p-4"
    >
      <div key={main.id}>{main.draw(true)}</div>
      {views.length > 1 && (
        // All of them, the large one too: none moves under the finger, and
        // focus stays on the one pressed.
        <ul className="mt-3 flex flex-wrap gap-2">
          {views.map(({ id, name, draw }) => (
            <li key={id} className="w-24 min-w-0">
              <button
                type="button"
                aria-pressed={id === main.id}
                onClick={() => {
                  setChosen(id);
                  remember(CHOSEN, id);
                }}
                className="w-full rounded-md p-1 text-center text-sm text-muted-foreground aria-pressed:bg-primary/10 aria-pressed:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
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
