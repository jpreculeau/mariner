import { useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { PrinterProfile } from "@/components/PrinterProfile";
import { toast } from "@/components/ui/sonner";
import { focusContent } from "@/hooks/use-focus-within";
import { api, type Settings, type SettingsResponse } from "@/lib/api";
import { helpForError } from "@/lib/help";
import { errorText, saidByThePage } from "@/lib/errors";
import { printerChanged } from "@/lib/printerModels";
import { useI18n, type TextKey } from "@/lib/i18n";

/** Asks which printer this is, until somebody says so or puts it off. */
export function WhichPrinter() {
  const { t, lang } = useI18n();
  const queryClient = useQueryClient();
  const { data } = useQuery({
    queryKey: ["settings"],
    queryFn: () => api.settings(),
  });
  const underWay = useRef(false);
  const [saving, setSaving] = useState(false);
  if (!data?.ask_which_printer) return null;

  const keep = async (changes: Partial<Settings>, said: TextKey) => {
    if (underWay.current) return;
    underWay.current = true;
    setSaving(true);
    try {
      const kept = await api.saveSettings(changes);
      queryClient.setQueryData<SettingsResponse>(["settings"], kept);
      printerChanged(queryClient);
      toast.success(t(said));
      // What had focus goes with the question.
      focusContent();
    } catch (failure) {
      if (!saidByThePage(failure))
        toast.error(errorText(failure, t, lang), helpForError(failure));
    } finally {
      underWay.current = false;
      setSaving(false);
    }
  };

  return (
    <section
      aria-label={t("profile.first.title")}
      className="card p-4.5 [&>form]:border-t-0 [&>form]:pt-0"
    >
      <PrinterProfile
        current={null}
        saving={saving}
        onUse={(profile) =>
          keep({ printer_profile: profile }, "settings.saved")
        }
        onLater={() => keep({ printer_later: true }, "profile.first.put")}
      />
    </section>
  );
}
