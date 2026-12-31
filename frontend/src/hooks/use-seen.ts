import { useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "@/components/ui/sonner";
import { errorText, saidByThePage } from "@/lib/errors";
import { helpForError } from "@/lib/help";
import { useI18n } from "@/lib/i18n";

/** To say of a notice of the home page that it was read, once however often
 * that is pressed. */
export function useSeen(say: (id: string) => Promise<void>) {
  const { t, lang } = useI18n();
  const queryClient = useQueryClient();
  const [saying, setSaying] = useState(false);
  // Known at once: two presses can come before the page is drawn again.
  const isSaying = useRef(false);

  const seen = async (id: string) => {
    if (isSaying.current) return;
    isSaying.current = true;
    setSaying(true);
    try {
      await say(id);
    } catch (failure) {
      if (!saidByThePage(failure)) {
        toast.error(errorText(failure, t, lang), helpForError(failure));
      }
    } finally {
      await queryClient.invalidateQueries({ queryKey: ["printStatus"] });
      isSaying.current = false;
      setSaying(false);
    }
  };
  return { seen, saying };
}
