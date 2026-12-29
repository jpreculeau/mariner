import type { ReactNode } from "react";
import { helpForError, openHelp, type HelpAt } from "@/lib/help";
import { errorText } from "@/lib/errors";
import { useI18n } from "@/lib/i18n";

/** Leads from what is wrong to what the guide says of it. */
export function WhatToDo({ at }: { at: HelpAt }) {
  const { t } = useI18n();
  return (
    <a
      href={`?help=${at}`}
      className="whitespace-nowrap rounded-sm font-semibold text-signal-ink underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      onClick={(event) => {
        // In another tab, where the reader asks for one.
        if (event.ctrlKey || event.metaKey || event.shiftKey) return;
        event.preventDefault();
        openHelp(at);
      }}
    >
      {t("help.what")}
    </a>
  );
}

/** What went wrong, in words, then what to do about it. */
export function ErrorLine({ error }: { error: unknown }): ReactNode {
  const { t, lang } = useI18n();
  return (
    <>
      {errorText(error, t, lang)} <WhatToDo at={helpForError(error)} />
    </>
  );
}
