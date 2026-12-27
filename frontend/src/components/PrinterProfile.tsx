import { useEffect, useRef, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { PrinterModelForm } from "@/components/PrinterModelForm";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  api,
  type PrinterProfile as Profile,
  type PrinterProfiles,
} from "@/lib/api";
import { errorText, saidByThePage } from "@/lib/errors";
import { useI18n, type TextKey } from "@/lib/i18n";
import {
  FIELD,
  fullName,
  MODEL_DRAFT,
  type ModelDraft,
  same,
  sameName,
} from "@/lib/printerModels";
import { saveAs } from "@/lib/save";

/** Which model the printer is: one that comes with Mariner, one added by hand,
 * or one from a file, whose figures are shown before it is used. */
export function PrinterProfile({
  current,
  saving,
  onUse,
  onLater,
}: {
  current: Profile | null;
  saving: boolean;
  onUse: (profile: Profile | null) => Promise<void>;
  /** Asked for the first time: put off, rather than choosing. */
  onLater?: () => void;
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
  const queryClient = useQueryClient();
  // The model being typed; null, a new one.
  const [typing, setTyping] = useState<Profile | null | undefined>(
    () => queryClient.getQueryData<ModelDraft>(MODEL_DRAFT)?.was,
  );
  const leaveTyping = () => {
    queryClient.removeQueries({ queryKey: MODEL_DRAFT });
    setTyping(undefined);
  };
  const Heading = onLater ? "h2" : "h3";
  const title = t(onLater ? "profile.first.title" : "profile.title");
  const [removing, setRemoving] = useState<Profile | null>(null);
  const underWay = useRef(false);
  const list = useRef<HTMLSelectElement>(null);
  const wasTyping = useRef(false);
  useEffect(() => {
    // Back from the form: what had focus went with it.
    if (wasTyping.current && typing === undefined) list.current?.focus();
    wasTyping.current = typing !== undefined;
  }, [typing]);
  if (!data) {
    if (!error || saidByThePage(error)) return null;
    return (
      <div className="grid justify-items-start gap-3 border-t pt-4">
        <Heading className="text-base font-semibold">{title}</Heading>
        <p role="alert" className="text-base text-danger">
          {errorText(error, t, lang)}
        </p>
        <Button variant="outline" onClick={() => refetch()}>
          {t("files.error.retry")}
        </Button>
      </div>
    );
  }

  if (typing !== undefined) {
    return (
      <PrinterModelForm
        was={typing}
        heading={Heading}
        onCancel={leaveTyping}
        onDone={async (profile) => {
          leaveTyping();
          setFailure(null);
          setSaid(null);
          if (typing) {
            // In use, the server has changed it there as well.
            setPicked(profile);
            queryClient.invalidateQueries({ queryKey: ["settings"] });
            queryClient.invalidateQueries({ queryKey: ["fileDetails"] });
            return;
          }
          setPicked(profile);
          await onUse(profile);
        }}
      />
    );
  }

  // Those there are, then what else is in use or was imported.
  const offered = [...data.profiles];
  for (const other of [current, imported]) {
    if (other && !offered.some((one) => same(one, other))) offered.push(other);
  }
  const shown = picked === undefined ? current : picked;
  const changed = !same(shown, current);
  const isIn = (all: Profile[]) => all.some((one) => same(one, shown));
  const imports = shown !== null && !isIn(data.profiles) && changed;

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
    if (saving || !changed || underWay.current) return;
    setSaid(null);
    setFailure(null);
    underWay.current = true;
    try {
      if (imports) {
        // From a file: it joins the list, in the place of one of that name.
        const was = data.profiles.find((one) => sameName(one, shown)) ?? null;
        const { profile, ...all } = await api.addProfile(shown, was);
        queryClient.setQueryData<PrinterProfiles>(["profiles"], all);
        setPicked(profile);
      }
      await onUse(shown);
    } catch (refused) {
      if (!saidByThePage(refused)) setFailure(refused);
    } finally {
      underWay.current = false;
    }
  };

  const remove = async () => {
    if (underWay.current || !removing) return;
    underWay.current = true;
    setFailure(null);
    setSaid(null);
    try {
      const all = await api.removeProfile(removing);
      queryClient.setQueryData<PrinterProfiles>(["profiles"], all);
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      queryClient.invalidateQueries({ queryKey: ["fileDetails"] });
      setImported(null);
      setPicked(undefined);
      setSaid("profile.removed");
    } catch (refused) {
      if (!saidByThePage(refused)) setFailure(refused);
    } finally {
      underWay.current = false;
      setRemoving(null);
    }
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
      <Heading id="profile-title" className="text-base font-semibold">
        {title}
      </Heading>
      <p className="text-base leading-relaxed text-muted-foreground">
        {t(onLater ? "profile.first.intro" : "profile.intro")}
      </p>
      <div className="grid gap-1.5">
        <label htmlFor="profile-model" className="text-sm font-medium">
          {t("profile.model")}
        </label>
        <select
          id="profile-model"
          ref={list}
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
              {index >= data.profiles.length
                ? t("profile.fromFile", { printer: fullName(one) })
                : data.added.some((added) => same(added, one))
                  ? t("profile.added", { printer: fullName(one) })
                  : fullName(one)}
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
              {fullName(shown)}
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
        <Button
          variant="outline"
          type="button"
          className="h-auto min-h-10 whitespace-normal"
          onClick={() => setTyping(null)}
        >
          {t("profile.add")}
        </Button>
        {shown && (isIn(data.profiles) || !changed) && !onLater && (
          <Button
            variant="outline"
            type="button"
            className="h-auto min-h-10 whitespace-normal"
            onClick={() => setTyping(shown)}
          >
            {t("profile.edit")}
          </Button>
        )}
        {shown && isIn(data.added) && !onLater && (
          <Button
            variant="outline"
            type="button"
            className="h-auto min-h-10 whitespace-normal"
            onClick={() => setRemoving(shown)}
          >
            {t("profile.remove")}
          </Button>
        )}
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
        {onLater && (
          <Button
            variant="ghost"
            type="button"
            className="h-auto min-h-10 whitespace-normal"
            aria-disabled={saving}
            onClick={onLater}
          >
            {t("profile.first.later")}
          </Button>
        )}
      </div>
      <Dialog
        open={removing !== null}
        onOpenChange={(open) => {
          if (!open) setRemoving(null);
        }}
      >
        <DialogContent
          className="sm:max-w-md"
          onCloseAutoFocus={(event) => {
            // The button that opened it may have gone with the model.
            event.preventDefault();
            list.current?.focus();
          }}
        >
          <DialogHeader>
            <DialogTitle className="[overflow-wrap:anywhere]">
              {t("profile.remove.title", {
                printer: removing ? fullName(removing) : "",
              })}
            </DialogTitle>
            <DialogDescription className="text-base leading-relaxed">
              {t("profile.remove.text")}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="gap-2 sm:gap-0">
            <Button
              type="button"
              variant="ghost"
              onClick={() => setRemoving(null)}
            >
              {t("common.cancel")}
            </Button>
            <Button type="button" variant="destructive" onClick={remove}>
              {t("profile.remove")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </form>
  );
}
