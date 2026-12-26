import { useRef, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { api, type PrinterProfile as Profile } from "@/lib/api";
import { errorText, saidByThePage } from "@/lib/errors";
import { useI18n, type TextKey } from "@/lib/i18n";
import { saveAs } from "@/lib/save";

const FIELD =
  "flex h-10 w-full rounded-md border border-input bg-background px-3 py-1 text-base shadow-sm ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

const nameOf = (profile: Profile) => `${profile.brand} ${profile.model}`;
const same = (one: Profile | null, other: Profile | null) =>
  JSON.stringify(one) === JSON.stringify(other);

/** Which model the printer is: one that comes with Mariner, or one from a
 * file, whose figures are shown before it is used. */
export function PrinterProfile({
  current,
  saving,
  onUse,
}: {
  current: Profile | null;
  saving: boolean;
  onUse: (profile: Profile | null) => Promise<void>;
}) {
  const { t, lang, number } = useI18n();
  const { data, error, refetch } = useQuery({
    queryKey: ["profiles"],
    queryFn: () => api.profiles(),
    staleTime: Infinity,
  });
  const [imported, setImported] = useState<Profile | null>(null);
  // What was picked and is not used yet; undefined, nothing was.
  const [picked, setPicked] = useState<Profile | null | undefined>(undefined);
  const [failure, setFailure] = useState<unknown>(null);
  const file = useRef<HTMLInputElement>(null);
  // What came of the last file given.
  const [said, setSaid] = useState<TextKey | null>(null);
  if (!data) {
    if (!error || saidByThePage(error)) return null;
    return (
      <div className="grid justify-items-start gap-3 border-t pt-4">
        <h3 className="text-base font-semibold">{t("profile.title")}</h3>
        <p role="alert" className="text-base text-danger">
          {errorText(error, t, lang)}
        </p>
        <Button variant="outline" onClick={() => refetch()}>
          {t("files.error.retry")}
        </Button>
      </div>
    );
  }

  // Those that come with Mariner, then what else is in use or was imported.
  const offered = [...data.profiles];
  for (const other of [current, imported]) {
    if (other && !offered.some((one) => same(one, other))) offered.push(other);
  }
  const shown = picked === undefined ? current : picked;
  const changed = !same(shown, current);

  const read = async (event: ChangeEvent<HTMLInputElement>) => {
    const given = event.target.files?.[0];
    // Emptied, for the same file to be picked again once corrected.
    event.target.value = "";
    if (!given) return;
    setFailure(null);
    setSaid(null);
    try {
      const { profile } = await api.readProfile(given);
      setImported(profile);
      setPicked(profile);
      setSaid(same(profile, current) ? "profile.read.same" : "profile.read");
    } catch (refused) {
      if (!saidByThePage(refused)) setFailure(refused);
    }
  };

  const use = async (event: FormEvent) => {
    event.preventDefault();
    if (saving || !changed) return;
    setSaid(null);
    await onUse(shown);
  };

  const save = async () => {
    setFailure(null);
    try {
      const { content, name } = await api.exportProfile();
      saveAs(content, name);
    } catch (refused) {
      if (!saidByThePage(refused)) setFailure(refused);
    }
  };

  const sides = (written: string) =>
    written
      .split("x")
      .map((side) => number(Number(side), side.includes(".") ? 1 : 0))
      .join("\u00a0×\u00a0");

  return (
    <form
      onSubmit={use}
      aria-labelledby="profile-title"
      className="grid gap-3 border-t pt-4"
    >
      <h3 id="profile-title" className="text-base font-semibold">
        {t("profile.title")}
      </h3>
      <p className="text-base leading-relaxed text-muted-foreground">
        {t("profile.intro")}
      </p>
      <div className="grid gap-1.5">
        <label htmlFor="profile-model" className="text-sm font-medium">
          {t("profile.model")}
        </label>
        <select
          id="profile-model"
          value={offered.findIndex((one) => same(one, shown))}
          onChange={(event) => {
            setFailure(null);
            setSaid(null);
            setPicked(offered[Number(event.target.value)] ?? null);
          }}
          className={FIELD}
        >
          <option value={-1}>{t("profile.none")}</option>
          {offered.map((one, index) => (
            <option key={index} value={index}>
              {index < data.profiles.length
                ? nameOf(one)
                : t("profile.fromFile", { printer: nameOf(one) })}
            </option>
          ))}
        </select>
      </div>
      {/* There before it has anything to say, so that it is read out. */}
      <div aria-live="polite" className="empty:absolute">
        {said && <p className="mb-2 text-base leading-relaxed">{t(said)}</p>}
        {shown && (
          <ul className="text-sm leading-relaxed text-muted-foreground">
            <li className="font-medium text-foreground [overflow-wrap:anywhere]">
              {nameOf(shown)}
            </li>
            <li>
              {t("profile.resolution", {
                size: shown.resolution.split("x").join("\u00a0×\u00a0"),
              })}
            </li>
            <li>{t("profile.volume", { size: sides(shown.xyz_size) })}</li>
            <li>
              {shown.vat_ml == null
                ? t("profile.vat.unknown")
                : t("profile.vat", { volume: number(shown.vat_ml, 0) })}
            </li>
          </ul>
        )}
      </div>
      {failure != null && (
        <p role="alert" className="text-base leading-relaxed text-danger">
          {errorText(failure, t, lang)}
        </p>
      )}
      <div className="flex flex-wrap gap-3">
        <Button
          type="submit"
          className="h-auto min-h-10 whitespace-normal"
          aria-disabled={saving || !changed}
        >
          {t("profile.use")}
        </Button>
        <input
          ref={file}
          type="file"
          accept=".toml"
          hidden
          data-testid="profile-file"
          onChange={read}
        />
        <Button
          variant="outline"
          type="button"
          className="h-auto min-h-10 whitespace-normal"
          onClick={() => file.current?.click()}
        >
          {t("profile.import")}
        </Button>
        {current && !changed && (
          <Button
            variant="outline"
            type="button"
            className="h-auto min-h-10 whitespace-normal"
            onClick={save}
          >
            {t("profile.export")}
          </Button>
        )}
      </div>
    </form>
  );
}
