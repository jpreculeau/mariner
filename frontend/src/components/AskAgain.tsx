import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { useAccess } from "@/lib/access";
import { useI18n } from "@/lib/i18n";

/**
 * The button that asks Mariner again where the page is opened from, with
 * what it tries said above it, and said below it when the answer changes
 * nothing.
 */
export function AskAgain() {
  const { t } = useI18n();
  const {
    retry,
    answeredAt,
    access,
    passwordHere,
    fromInternet,
    codeSet,
    keysSet,
    keysHere,
  } = useAccess();
  const [same, setSame] = useState(false);
  // How the screen stood when the button was pressed, and when Mariner
  // had last answered.
  const pressed = useRef<{ stood: string; at?: number } | null>(null);
  const stands = [
    access,
    passwordHere,
    fromInternet,
    codeSet,
    keysSet,
    keysHere,
  ].join();
  useEffect(() => {
    const was = pressed.current;
    // Not answered yet, or not answered at all: said by the Gate if it
    // cannot be reached.
    if (!was || answeredAt === was.at) return;
    pressed.current = null;
    if (was.stood === stands) setSame(true);
  }, [answeredAt, stands]);

  return (
    <div className="grid gap-2">
      <p id="access-again-what" className="text-sm text-muted-foreground">
        {t("access.key.again.what")}
      </p>
      <Button
        type="button"
        variant="outline"
        aria-describedby="access-again-what"
        onClick={() => {
          setSame(false);
          pressed.current = { stood: stands, at: answeredAt };
          retry();
        }}
      >
        {t("internet.again")}
      </Button>
      {/* Kept in the page, empty: a reader hears what is put in it. */}
      <p aria-live="polite" className="min-h-0 text-sm text-muted-foreground">
        {same ? t("access.key.again.same") : ""}
      </p>
    </div>
  );
}
