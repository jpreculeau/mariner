import { useId, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { toast } from "@/components/ui/sonner";
import { api, type PrinterLink, type SettingsResponse } from "@/lib/api";
import { errorText, saidByThePage } from "@/lib/errors";
import { useI18n, type TextKey } from "@/lib/i18n";
import { setSupportedKinds } from "@/lib/kinds";
import { FIELD } from "@/lib/printerModels";

const KINDS: [string, TextKey][] = [
  ["serial", "link.serial"],
  ["sdcp", "link.sdcp"],
  ["odyssey", "link.odyssey"],
];

/** How Mariner reaches the printer. Kept, it is tried at once: whether the
 * printer answers is what somebody wants to know. */
export function PrinterLinkForm({ link }: { link: PrinterLink }) {
  const { t, lang } = useI18n();
  const queryClient = useQueryClient();
  const id = useId();
  const [kind, setKind] = useState(link.kind);
  const [address, setAddress] = useState(link.address);
  const [busy, setBusy] = useState(false);
  const underWay = useRef(false);
  const overTheNetwork = kind !== "serial";

  const keep = async () => {
    if (underWay.current) return;
    underWay.current = true;
    setBusy(true);
    try {
      const kept = await api.saveSettings({ printer_link: { kind, address } });
      queryClient.setQueryData<SettingsResponse>(["settings"], kept);
      if (kept.supported_extensions)
        setSupportedKinds(kept.supported_extensions);
      const { state } = await api.printStatus();
      if (state === "CLOSED") toast.error(t("link.silent"));
      else toast.success(t("link.answers"));
    } catch (failure) {
      if (!saidByThePage(failure)) toast.error(errorText(failure, t, lang));
    } finally {
      queryClient.invalidateQueries({ queryKey: ["printStatus"] });
      underWay.current = false;
      setBusy(false);
    }
  };

  return (
    <form
      className="grid gap-4 border-t pt-4"
      onSubmit={(event) => {
        event.preventDefault();
        keep();
      }}
    >
      <div className="grid gap-1.5">
        <label htmlFor={`${id}-kind`} className="text-sm font-medium">
          {t("link.kind")}
        </label>
        <select
          id={`${id}-kind`}
          value={kind}
          className={FIELD}
          onChange={(event) => setKind(event.target.value)}
        >
          {KINDS.map(([value, label]) => (
            <option key={value} value={value}>
              {t(label)}
            </option>
          ))}
        </select>
      </div>
      {overTheNetwork && (
        <div className="grid gap-1.5">
          <label htmlFor={`${id}-address`} className="text-sm font-medium">
            {t("link.address")}
          </label>
          <input
            id={`${id}-address`}
            value={address}
            required
            maxLength={253}
            autoComplete="off"
            autoCapitalize="none"
            spellCheck={false}
            aria-describedby={`${id}-hint`}
            className={FIELD}
            onChange={(event) => setAddress(event.target.value)}
          />
          <p
            id={`${id}-hint`}
            className="text-sm leading-relaxed text-muted-foreground"
          >
            {t("link.address.hint")}
          </p>
        </div>
      )}
      <div>
        <Button
          type="submit"
          variant="outline"
          className="gap-2"
          aria-disabled={busy}
        >
          {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
          {t("link.save")}
        </Button>
      </div>
    </form>
  );
}
