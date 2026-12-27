import { useEffect, useId, useRef, useState } from "react";
import type { FormEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import {
  api,
  ApiError,
  type PrinterProfile,
  type PrinterProfiles,
} from "@/lib/api";
import { errorText, saidByThePage } from "@/lib/errors";
import { useI18n, type TextKey } from "@/lib/i18n";
import {
  FIELD,
  fullName,
  MODEL_DRAFT,
  type ModelDraft,
} from "@/lib/printerModels";

const BUILT_IN = ["heater", "fan", "light"] as const;
const SIDES = ["width", "depth", "height"] as const;
// What the server says of a field, in the words of the page.
const WRONG: Record<string, TextKey> = {
  brand: "profile.wrong.name",
  model: "profile.wrong.name",
  resolution: "profile.wrong.resolution",
  xyz_size: "profile.wrong.xyz_size",
  vat_ml: "profile.wrong.vat_ml",
};

/** The figures of a printer, typed by hand. Whether they can be taken is for
 * the server to say: the same bounds then hold for a file. */
export function PrinterModelForm({
  was,
  onDone,
  onCancel,
  heading: Heading,
}: {
  /** The model to change; null, a new one. */
  was: PrinterProfile | null;
  onDone: (profile: PrinterProfile) => void;
  onCancel: () => void;
  heading: "h2" | "h3";
}) {
  const { t, lang, number } = useI18n();
  const queryClient = useQueryClient();
  const id = useId();
  const first = useRef<HTMLInputElement>(null);
  const form = useRef<HTMLFormElement>(null);
  const underWay = useRef(false);
  const [busy, setBusy] = useState(false);
  const [wrong, setWrong] = useState<{ field?: string; text: string } | null>(
    null,
  );
  // As it is written in the reader's language: 192,5 in French.
  const written = (text = "") =>
    text.replace(".", number(1.5, 1).replace(/\d/g, ""));
  // What is typed outlives this form, which goes with what is around it: when
  // Mariner does not answer for a while, or a print begins.
  const [restored] = useState(() =>
    queryClient.getQueryData<ModelDraft>(MODEL_DRAFT),
  );
  const [typed, setTyped] = useState<ModelDraft>(
    restored ?? {
      was,
      brand: was?.brand ?? "",
      model: was?.model ?? "",
      screen: was?.resolution.split("x") ?? ["", ""],
      volume: was?.xyz_size.split("x").map(written) ?? ["", "", ""],
      builtIn: was?.built_in ?? [],
      vat: was?.vat_ml == null ? "" : written(String(was.vat_ml)),
    },
  );
  const { brand, model, screen, volume, vat, builtIn } = typed;
  const change = (part: Partial<ModelDraft>) =>
    setTyped((before) => ({ ...before, ...part }));
  useEffect(() => {
    queryClient.setQueryDefaults(MODEL_DRAFT, { gcTime: Infinity });
    queryClient.setQueryData(MODEL_DRAFT, typed);
  }, [queryClient, typed]);

  useEffect(() => {
    // Found again as it was left: focus is where the reader has it.
    if (!restored) first.current?.focus();
  }, [restored]);
  // To what is to be corrected, once it is marked.
  useEffect(() => {
    if (wrong?.field) {
      form.current?.querySelector<HTMLElement>("[aria-invalid=true]")?.focus();
    }
  }, [wrong]);

  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (underWay.current) return;
    underWay.current = true;
    setBusy(true);
    setWrong(null);
    // "1,5" is one and a half, but in English "1,000" is a thousand: left as
    // it is, for the server to refuse rather than take it for one.
    const typed = (text: string) =>
      lang === "en" && /,\d{3}$/.test(text.trim())
        ? text.trim()
        : text.trim().replace(",", ".");
    const amount = typed(vat);
    try {
      const { profile, ...all } = await api.addProfile(
        {
          brand,
          model,
          resolution: screen.map(typed).join("x"),
          xyz_size: volume.map(typed).join("x"),
          ...(builtIn.length && { built_in: builtIn }),
          ...(was?.sources && { sources: was.sources }),
          ...(amount && {
            vat_ml: Number.isNaN(Number(amount)) ? amount : Number(amount),
          }),
        },
        was,
      );
      queryClient.setQueryData<PrinterProfiles>(["profiles"], all);
      onDone(profile);
    } catch (failure) {
      if (saidByThePage(failure)) return;
      const field = failure instanceof ApiError ? failure.field : undefined;
      setWrong(
        field && WRONG[field]
          ? { field, text: t(WRONG[field]) }
          : { text: errorText(failure, t, lang) },
      );
    } finally {
      underWay.current = false;
      setBusy(false);
    }
  };

  const about = (field: string) => ({
    "aria-invalid": wrong?.field === field || undefined,
    "aria-describedby": wrong?.field === field ? `${id}-wrong` : undefined,
    className: FIELD,
  });
  const said = (field?: string) =>
    wrong &&
    wrong.field === field && (
      <p
        id={`${id}-wrong`}
        role="alert"
        className="text-base leading-relaxed text-danger"
      >
        {wrong.text}
      </p>
    );
  const numbers = (
    field: string,
    legend: TextKey,
    values: string[],
    set: (values: string[]) => void,
    mode: "numeric" | "decimal",
    named: readonly (typeof SIDES)[number][],
  ) => (
    <fieldset className="grid min-w-0 gap-1.5">
      <legend className="mb-1.5 text-sm font-medium">{t(legend)}</legend>
      <div className="flex flex-wrap gap-3">
        {named.map((side, index) => (
          <div key={side} className="grid min-w-0 flex-1 basis-20 gap-1">
            <label
              htmlFor={`${id}-${field}-${side}`}
              className="text-sm text-muted-foreground"
            >
              {t(`profile.form.${side}`)}
            </label>
            <input
              id={`${id}-${field}-${side}`}
              value={values[index]}
              inputMode={mode}
              autoComplete="off"
              onChange={(event) =>
                set(
                  values.map((value, at) =>
                    at === index ? event.target.value : value,
                  ),
                )
              }
              {...about(field)}
            />
          </div>
        ))}
      </div>
      {said(field)}
    </fieldset>
  );

  return (
    <form
      ref={form}
      onSubmit={save}
      noValidate
      aria-labelledby={`${id}-title`}
      className="grid gap-4 border-t pt-4"
    >
      <Heading
        id={`${id}-title`}
        className="text-base font-semibold [overflow-wrap:anywhere]"
      >
        {was
          ? t("profile.form.edit", { printer: fullName(was) })
          : t("profile.form.add")}
      </Heading>
      <p className="text-base leading-relaxed text-muted-foreground">
        {t("profile.form.intro")}
      </p>
      <div className="grid gap-1.5">
        <label htmlFor={`${id}-brand`} className="text-sm font-medium">
          {t("profile.form.brand")}
        </label>
        <input
          id={`${id}-brand`}
          ref={first}
          value={brand}
          autoComplete="off"
          onChange={(event) => change({ brand: event.target.value })}
          {...about("brand")}
        />
        {said("brand")}
      </div>
      <div className="grid gap-1.5">
        <label htmlFor={`${id}-model`} className="text-sm font-medium">
          {t("profile.form.model")}
        </label>
        <input
          id={`${id}-model`}
          value={model}
          autoComplete="off"
          onChange={(event) => change({ model: event.target.value })}
          {...about("model")}
        />
        {said("model")}
      </div>
      {numbers(
        "resolution",
        "profile.form.screen",
        screen,
        (screen) => change({ screen }),
        "numeric",
        ["width", "height"],
      )}
      {numbers(
        "xyz_size",
        "profile.form.volume",
        volume,
        (volume) => change({ volume }),
        "decimal",
        SIDES,
      )}
      <div className="grid gap-1.5">
        <label htmlFor={`${id}-vat`} className="text-sm font-medium">
          {t("profile.form.vat")}
        </label>
        <input
          id={`${id}-vat`}
          value={vat}
          inputMode="decimal"
          autoComplete="off"
          onChange={(event) => change({ vat: event.target.value })}
          {...about("vat_ml")}
        />
        {said("vat_ml")}
      </div>
      <fieldset className="grid gap-2">
        <legend className="mb-1.5 text-sm font-medium">
          {t("profile.form.builtIn")}
        </legend>
        {BUILT_IN.map((kind) => (
          <label key={kind} className="flex items-center gap-3 text-base">
            <input
              type="checkbox"
              checked={builtIn.includes(kind)}
              onChange={(event) =>
                change({
                  builtIn: BUILT_IN.filter((one) =>
                    one === kind ? event.target.checked : builtIn.includes(one),
                  ),
                })
              }
              className="h-5 w-5 shrink-0 accent-signal-ink ring-offset-card focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
            />
            {t(`profile.form.builtIn.${kind}`)}
          </label>
        ))}
      </fieldset>
      {said()}
      <div className="flex flex-wrap gap-3">
        <Button
          type="submit"
          className="h-auto min-h-11 whitespace-normal"
          aria-disabled={busy}
        >
          {t(was ? "profile.form.save" : "profile.form.use")}
        </Button>
        <Button
          type="button"
          variant="secondary"
          className="h-auto min-h-11"
          aria-disabled={busy}
          onClick={() => {
            // Sent already: it is too late to change one's mind.
            if (!underWay.current) onCancel();
          }}
        >
          {t("common.cancel")}
        </Button>
      </div>
    </form>
  );
}
