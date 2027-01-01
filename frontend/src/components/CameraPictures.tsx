import type { CameraNow } from "@/lib/api";
import { WhatToDo } from "@/components/WhatToDo";
import { PICTURES, PROBLEMS } from "@/lib/cameras";
import { useCameraPicture } from "@/hooks/use-camera-picture";
import { useCameras } from "@/hooks/use-cameras";
import { formatMoment, useI18n } from "@/lib/i18n";

/** The last picture of one camera, or why there is none. */
export function CameraPicture({ camera }: { camera: CameraNow }) {
  const { t, lang } = useI18n();
  const { name, problem } = camera;
  const picture = useCameraPicture(camera);
  return (
    <figure className="min-w-0">
      {picture ? (
        <img
          src={picture.url}
          alt={t("cameras.picture", { name })}
          className="w-full rounded-md border bg-muted"
        />
      ) : (
        <div className="flex aspect-[4/3] items-center justify-center rounded-md border bg-muted p-4">
          <p className="max-w-prose text-center text-base leading-relaxed">
            {t(
              problem
                ? (PROBLEMS[problem] ?? PROBLEMS.failed)
                : "cameras.taking",
            )}{" "}
            {problem && <WhatToDo at="cameras.help-no-picture" />}
          </p>
        </div>
      )}
      <figcaption className="mt-2 text-sm text-muted-foreground">
        <span className="break-words font-medium text-foreground">{name}</span>
        {picture && (
          <> {t("cameras.takenAt", { date: formatMoment(lang, picture.at) })}</>
        )}
      </figcaption>
    </figure>
  );
}

/** What the cameras see, on the dashboard; nothing where there is none. */
export function CameraPictures() {
  const { t } = useI18n();
  const { data } = useCameras();
  if (!data?.cameras.length) return null;
  return (
    <section
      id={PICTURES}
      aria-label={t("cameras.title")}
      className="card p-4.5"
    >
      <h2 className="mb-4 text-lg font-semibold">{t("cameras.title")}</h2>
      <div className="grid gap-6 sm:grid-cols-2">
        {data.cameras.map((camera) => (
          <CameraPicture key={camera.id} camera={camera} />
        ))}
      </div>
    </section>
  );
}
