import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { useAccess } from "@/lib/access";
import { useI18n } from "@/lib/i18n";

/**
 * The button that asks Meepearl again where the page is opened from, with
 * what it tries said above it, and said below it when the answer changes
 * nothing. Where the screen already says why to ask, `withWhat` is false.
 */
export function AskAgain({ withWhat = true }: { withWhat?: boolean }) {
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
  // What the press came to, where it changed nothing to see: Meepearl said
  // the same, or could not be asked (what was shown then stays shown).
  const [said, setSaid] = useState<"same" | "failed" | null>(null);
  // How the screen stood when the button was pressed, and when Meepearl
  // had last answered, or last failed to.
  const pressed = useRef<{
    stood: string;
    at?: number;
    failedAt?: number;
  } | null>(null);
  // The answer Meepearl had last given when it could not be reached.
  const failedSince = useRef<number | null>(null);
  const stands = [
    access,
    passwordHere,
    fromInternet,
    codeSet,
    keysSet,
    keysHere,
  ].join();
  const stoodBefore = useRef(stands);
  useEffect(() => {
    const was = pressed.current;
    // The screen is another since: "nothing has changed" was about the one
    // before, and no longer true of this one.
    if (stoodBefore.current !== stands) {
      stoodBefore.current = stands;
      if (!was) setSaid((now) => (now === "same" ? null : now));
    }
    if (!was) {
      // Nothing was asked from here. But where it was said that Meepearl
      // could not be reached, and it has answered since (the page asks
      // again by itself), that is no longer true.
      if (failedSince.current !== null && answeredAt !== failedSince.current) {
        failedSince.current = null;
        setSaid((now) => (now === "failed" ? null : now));
      }
      return;
    }
    if (answeredAt !== was.at) {
      pressed.current = null;
      if (was.stood === stands) setSaid("same");
    } else if (failedAt !== was.failedAt) {
      pressed.current = null;
      failedSince.current = answeredAt ?? 0;
      setSaid("failed");
    }
  }, [answeredAt, failedAt, stands]);

  return (
    <div className="grid gap-2">
      {withWhat && (
        <p id="access-again-what" className="text-sm text-muted-foreground">
          {t("access.key.again.what")}
        </p>
      )}
      <Button
        type="button"
        variant="secondary"
        aria-describedby={withWhat ? "access-again-what" : undefined}
        onClick={() => {
          setSaid(null);
          failedSince.current = null;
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
