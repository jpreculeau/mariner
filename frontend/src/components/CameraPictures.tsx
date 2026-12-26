import { useEffect, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api, type CameraNow, type CameraProblem } from "@/lib/api";
import { useCameras } from "@/hooks/use-cameras";
import { formatMoment, useI18n, type TextKey } from "@/lib/i18n";

const PROBLEMS: Record<CameraProblem, TextKey> = {
  unreachable: "cameras.problem.unreachable",
  no_answer: "cameras.problem.no_answer",
  certificate: "cameras.problem.certificate",
  not_secured: "cameras.problem.not_secured",
  refused: "cameras.problem.refused",
  too_large: "cameras.problem.too_large",
  not_a_picture: "cameras.problem.not_a_picture",
  no_tool: "cameras.problem.no_tool",
  no_camera: "cameras.problem.no_camera",
  failed: "cameras.problem.failed",
};

/** The last picture of one camera, or why there is none. */
export function CameraPicture({ camera }: { camera: CameraNow }) {
  const { t, lang } = useI18n();
  const { id, name, taken_at, problem } = camera;
  const { data } = useQuery({
    queryKey: ["camera-picture", id, taken_at],
    queryFn: async () => ({
      picture: await api.cameraPicture(id),
      at: taken_at as number,
    }),
    enabled: taken_at !== null,
    // The one before stays until the next is there, and is then let go.
    placeholderData: keepPreviousData,
    gcTime: 0,
    staleTime: Infinity,
  });
  const [shown, setShown] = useState<{ url: string; at: number } | null>(null);
  useEffect(() => {
    if (!data) return;
    const url = URL.createObjectURL(data.picture);
    setShown({ url, at: data.at });
    return () => URL.revokeObjectURL(url);
  }, [data]);

  const picture = problem ? null : shown;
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
            )}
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
      aria-label={t("cameras.title")}
      className="mt-6 rounded-lg border bg-card p-6"
    >
      <h2 className="mb-4 text-base font-semibold">{t("cameras.title")}</h2>
      <div className="grid gap-6 sm:grid-cols-2">
        {data.cameras.map((camera) => (
          <CameraPicture key={camera.id} camera={camera} />
        ))}
      </div>
    </section>
  );
}
