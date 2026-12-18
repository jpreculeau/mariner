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
    failedAt,
    access,
    passwordHere,
    fromInternet,
    codeSet,
    keysSet,
    keysHere,
  } = useAccess();
  // What the press came to, where it changed nothing to see: Mariner said
  // the same, or could not be asked (what was shown then stays shown).
  const [said, setSaid] = useState<"same" | "failed" | null>(null);
  // How the screen stood when the button was pressed, and when Mariner
  // had last answered, or last failed to.
  const pressed = useRef<{
    stood: string;
    at?: number;
    failedAt?: number;
  } | null>(null);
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
    // Nothing was asked from here, or nothing has come of it yet.
    if (!was) return;
    if (answeredAt !== was.at) {
      pressed.current = null;
      if (was.stood === stands) setSaid("same");
    } else if (failedAt !== was.failedAt) {
      pressed.current = null;
      setSaid("failed");
    }
  }, [answeredAt, failedAt, stands]);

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
          setSaid(null);
          pressed.current = { stood: stands, at: answeredAt, failedAt };
          retry();
        }}
      >
        {t("internet.again")}
      </Button>
      {/* Kept in the page, empty: a reader hears what is put in it. */}
      <p aria-live="polite" className="min-h-0 text-sm text-muted-foreground">
        {said === "same"
          ? t("access.key.again.same")
          : said === "failed"
            ? t("access.key.again.failed")
            : ""}
      </p>
    </div>
  );
}
