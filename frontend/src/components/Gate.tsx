import { useContext, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { Loader2, Lock, Printer, WifiOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ThemeSwitcher } from "@/components/ThemeSwitcher";
import { HelpButton } from "@/components/Help";
import { AskAgain } from "@/components/AskAgain";
import { PasswordForm } from "@/components/PasswordForm";
import { SignInAlertsContext } from "@/components/signInAlerts";
import { useAccess } from "@/lib/access";
import { ApiError } from "@/lib/api";
import { ErrorLine, WhatToDo } from "@/components/WhatToDo";
import { helpForError } from "@/lib/help";
import { errorText, saidByThePage, waitSeconds } from "@/lib/errors";
import { useI18n, type TextKey } from "@/lib/i18n";
import { usePageTitle } from "@/hooks/use-page-title";
import { canSignIn } from "@/lib/webauthn";

/**
 * Shows the page to who is signed in, and to anyone else what signs in.
 *
 * Nothing of the printer is drawn, or asked of Mariner, before that.
 */
export function Gate({ children }: { children: ReactNode }) {
  const {
    access,
    retry,
    failure,
    keysSet,
    keysHere,
    passwordHere,
    fromInternet,
    codeSet,
  } = useAccess();
  const { t, lang } = useI18n();
  // Mariner answered, to say that it will not: its reason is what helps
  // (a name it does not answer to, say), not "check that it is on".
  const refusedBy =
    failure instanceof ApiError && failure.status > 0 ? failure : null;

  // When the page opens after a form, put focus in it: the form went
  // with what had focus, and nothing else says that it worked. Not in a
  // page that opens signed in: nothing was lost. A form that gives way to
  // the screen of the keys (the password is not taken) counts as one that
  // went: that screen takes focus.
  const shownAForm = useRef(false);
  const askedAgain = useRef(false);
  // Kept as it is (tests "even from another control" and "...outside the
  // gate"): focus is taken even when it is on a control that survives the
  // change, and passwordHere must be a dependency to track a form shown
  // after the page opened on the keys-only screen.
  useEffect(() => {
    if (access !== "in") {
      shownAForm.current =
        access === "choose" || (access === "sign-in" && passwordHere);
    } else if (shownAForm.current) {
      shownAForm.current = false;
      document.getElementById("content")?.focus();
    }
  }, [access, passwordHere]);

  // From one of its screens to another, focus has a place to go when
  // what had it went: the button to try again.
  const againButton = useRef<HTMLButtonElement>(null);
  const before = useRef(access);
  useEffect(() => {
    const was = before.current;
    before.current = access;
    if (was === access) return;
    const asked = askedAgain.current;
    if (access !== "checking") askedAgain.current = false;
    if (asked && access === "unreachable") {
      // Still not reached: back on the button, to press it again.
      againButton.current?.focus();
      return;
    }
    // A page that is opening lost nothing: focus is left where the
    // browser put it.
    const opening = was === "checking" && !asked;
    const nowhere =
      !document.activeElement || document.activeElement === document.body;
    // What had focus went with the screen it was on.
    if (!opening && nowhere) document.getElementById("content")?.focus();
  }, [access]);

  // When one sign-in screen replaces another, and what had focus went
  // with the first, the heading of the new one takes it: the password
  // field does so itself where no key button is shown above it.
  const kind =
    access !== "sign-in"
      ? null
      : !passwordHere
        ? "keys"
        : // With the key's button or without: what stands under it, and
          // may have had focus, is not the same.
          `${fromInternet && !codeSet ? "no-code" : "form"}${
            keysSet && keysHere && canSignIn() ? "+key" : ""
          }`;
  const drawn = useRef({ access, kind });
  useEffect(() => {
    const was = drawn.current;
    drawn.current = { access, kind };
    if (was.access !== "sign-in" || access !== "sign-in") return;
    if (was.kind === kind) return;
    if (document.activeElement && document.activeElement !== document.body)
      return;
    document.querySelector<HTMLElement>("#content h1")?.focus();
  }, [access, kind]);

  if (access === "in") return <>{children}</>;

  const named: Partial<Record<typeof access, TextKey>> = {
    checking: "access.checking",
    unreachable: refusedBy
      ? "access.refused.title"
      : "dashboard.unreachable.title",
    shut: "access.shut.title",
  };

  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="border-b bg-card/80">
        <div className="container flex h-14 items-center justify-between">
          <div className="flex items-center gap-2">
            <div
              className="flex h-8 w-8 items-center justify-center rounded bg-primary"
              aria-hidden
            >
              <Printer className="h-4 w-4 text-primary-foreground" />
            </div>
            <span className="font-display text-lg font-semibold">
              Mariner 2
            </span>
          </div>
          {/* The language and the typeface, before anything is typed. */}
          <div className="flex items-center gap-1">
            <ThemeSwitcher />
            <HelpButton at="password-and-settings" />
          </div>
        </div>
      </header>
      {named[access] && <Named title={t(named[access]!)} />}
      <main id="content" tabIndex={-1} className="focus:outline-none">
        <div className="container max-w-md py-10">
          {access === "checking" && (
            <div
              role="status"
              className="flex flex-col items-center card px-6 py-16"
            >
              <Loader2
                className="h-8 w-8 animate-spin text-signal-ink"
                aria-hidden
              />
              <h1 className="mt-4 text-sm font-normal text-muted-foreground">
                {t("access.checking")}
              </h1>
            </div>
          )}
          {access === "unreachable" && (
            <div
              role="alert"
              className="flex flex-col items-center rounded-lg border border-danger/30 bg-destructive/5 px-6 py-12 text-center"
            >
              <WifiOff className="h-8 w-8 text-danger" aria-hidden />
              <h1 className="mt-4 text-lg font-semibold">
                {t(
                  refusedBy
                    ? "access.refused.title"
                    : "dashboard.unreachable.title",
                )}
              </h1>
              <p className="mt-1 text-base leading-relaxed text-muted-foreground [overflow-wrap:anywhere]">
                {refusedBy ? (
                  <ErrorLine error={refusedBy} />
                ) : (
                  <>
                    {t("dashboard.unreachable.text")}{" "}
                    <WhatToDo at="errors.error-network" />
                  </>
                )}
              </p>
              {/* Asking again shows "Opening Mariner…" meanwhile. */}
              <Button
                ref={againButton}
                variant="secondary"
                className="mt-4"
                onClick={() => {
                  askedAgain.current = true;
                  retry();
                }}
              >
                {t("files.error.retry")}
              </Button>
            </div>
          )}
          {access === "shut" && (
            <div
              role="alert"
              className="flex flex-col items-center rounded-lg border border-danger/30 bg-destructive/5 px-6 py-12 text-center"
            >
              <Lock className="h-8 w-8 text-danger" aria-hidden />
              <h1 className="mt-4 text-lg font-semibold">
                {t("access.shut.title")}
              </h1>
              <p className="mt-1 text-base leading-relaxed text-muted-foreground">
                {t("access.shut.text")}{" "}
                <WhatToDo at="errors.error-state_unavailable" />
              </p>
            </div>
          )}
          {(access === "choose" || (access === "sign-in" && passwordHere)) && (
            <PasswordForm
              mode={access}
              // Never at the first visit: nothing is kept to sign in with.
              above={
                access === "sign-in" && keysSet && keysHere && canSignIn() ? (
                  <KeySignIn />
                ) : null
              }
            />
          )}
          {access === "sign-in" && !passwordHere && (
            // Its own effects run before the one above: it still holds
            // whether the screen before this one was a form.
            <KeysOnly afterAForm={shownAForm} />
          )}
        </div>
      </main>
    </div>
  );
}

/** Names the page in the browser's tab, for a state that has no form. */
function Named({ title }: { title: string }) {
  usePageTitle(title);
  return null;
}

/**
 * The sign-in screen where the password is not taken: the page is seen
 * from the Internet, and only access keys sign in there.
 */
function KeysOnly({ afterAForm }: { afterAForm: { current: boolean } }) {
  const { t } = useI18n();
  const { keysSet, keysHere, signedOutUnasked } = useAccess();
  usePageTitle(t("title.signIn"));
  const canUse = keysSet && keysHere && canSignIn();
  // Replacing the form the reader was on: focus has nowhere else to go,
  // and the new screen is read.
  const heading = useRef<HTMLHeadingElement>(null);
  // Not the same as the "kind" effect in Gate: that one leaves focus on a
  // control that is still there, this one takes it.
  useEffect(() => {
    if (afterAForm.current) heading.current?.focus();
  }, [afterAForm]);
  return (
    <div className="grid gap-4 card p-6">
      <div>
        <h1 ref={heading} tabIndex={-1} className="text-2xl font-semibold">
          {t("signIn.heading")}
        </h1>
        {signedOutUnasked && (
          <p className="mt-2 text-base leading-relaxed text-muted-foreground">
            {t("signIn.signedOut")}
          </p>
        )}
      </div>
      <p className="text-base leading-relaxed">{t("access.key.only")}</p>
      {canUse && <KeySignIn />}
      {/* Why there is no button, where there is none. */}
      {!keysSet && (
        <p className="text-base leading-relaxed text-muted-foreground">
          {t("access.key.noneUsable")}
        </p>
      )}
      {keysSet && !keysHere && (
        <p className="text-base leading-relaxed text-muted-foreground">
          {t("access.key.openPublic")}
        </p>
      )}
      {keysSet && keysHere && !canSignIn() && (
        <p className="text-base leading-relaxed text-muted-foreground">
          {t("access.key.unsupported")}
        </p>
      )}
      {/* For who has come home meanwhile. */}
      <AskAgain />
    </div>
  );
}

/** What the device did when it did not sign in. */
function deviceRefusal(failure: unknown): TextKey | null {
  if (failure instanceof ApiError) return null;
  if (failure instanceof DOMException && failure.name === "NotAllowedError") {
    return "access.key.cancelled";
  }
  return "access.key.failed";
}

/** The button that signs in with the access key of this device. */
function KeySignIn() {
  const { t, lang } = useI18n();
  const { signInWithKey, passwordHere, fromInternet, codeSet } = useAccess();
  const { passwordStarted, keyStarted } = useContext(SignInAlertsContext);
  const [busy, setBusy] = useState(false);
  const [waiting, setWaiting] = useState(false);
  // Kept as it came, and worded when drawn: in the language the page is
  // in by then.
  const [refused, setRefused] = useState<{ why: unknown; said: number } | null>(
    null,
  );
  const said = useRef(0);
  // Known at once, where `busy` is only once the page is drawn again.
  const underWay = useRef(false);
  const button = useRef<HTMLButtonElement>(null);
  // The page may go while the device is asked: nothing is set then.
  const here = useRef(true);
  // The device is asked for as long as the button is there: when it goes,
  // the question goes with it.
  const asking = useRef<AbortController | null>(null);
  useEffect(
    () => () => {
      here.current = false;
      asking.current?.abort();
    },
    [],
  );
  // A password sign-in has started: its alert replaces this one.
  useEffect(() => {
    if (passwordStarted > 0) setRefused(null);
  }, [passwordStarted]);

  const press = async () => {
    if (underWay.current) return;
    underWay.current = true;
    setBusy(true);
    setWaiting(true);
    setRefused(null);
    keyStarted();
    asking.current = new AbortController();
    try {
      await signInWithKey(asking.current.signal);
    } catch (failure) {
      // The screen that replaces this one says it.
      if (saidByThePage(failure)) return;
      if (here.current) {
        setRefused({ why: failure, said: ++said.current });
        // The button is what is tried again.
        button.current?.focus();
      }
    } finally {
      underWay.current = false;
      if (here.current) {
        setBusy(false);
        setWaiting(false);
      }
    }
  };

  const key = refused ? deviceRefusal(refused.why) : null;
  // The throttles are about attempts here, not about passwords.
  const throttle = (failure: unknown): string | null => {
    if (!(failure instanceof ApiError)) return null;
    if (failure.code === "sign_in_closed") return t("access.key.closed");
    if (failure.code !== "too_many_attempts") return null;
    const seconds = waitSeconds(failure);
    return seconds
      ? t("access.key.wait", { seconds })
      : t("access.key.wait.unknown");
  };
  const words = !refused
    ? null
    : key
      ? t(key)
      : (throttle(refused.why) ?? errorText(refused.why, t, lang));
  // The password is no way out where it is not taken, or where it needs a
  // code that is not set up.
  const passwordServes = passwordHere && !(fromInternet && !codeSet);
  const more =
    refused?.why instanceof ApiError && refused.why.code === "passkey_refused"
      ? t(
          passwordServes
            ? "access.key.refused.password"
            : "access.key.refused.noPassword",
        )
      : null;

  return (
    <div className="grid gap-2">
      <div className="flex flex-col">
        <Button
          ref={button}
          type="button"
          size="lg"
          className="gap-2 px-4"
          aria-disabled={busy || undefined}
          aria-describedby={words ? "key-sign-in-error" : undefined}
          onClick={press}
        >
          {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
          {t("access.key.signIn")}
        </Button>
        {/* Kept in the page, empty: a reader hears what is put in it. */}
        <p
          aria-live="polite"
          className={`min-h-0 text-sm text-muted-foreground${waiting ? " mt-2" : ""}`}
        >
          {waiting ? t("access.key.waiting") : ""}
        </p>
      </div>
      {words && (
        <p
          key={refused?.said}
          id="key-sign-in-error"
          role="alert"
          className="text-sm leading-relaxed text-danger [overflow-wrap:anywhere]"
        >
          {more ? `${words} ${more}` : words}
          {!key && (
            <>
              {" "}
              <WhatToDo at={helpForError(refused?.why)} />
            </>
          )}
        </p>
      )}
    </div>
  );
}
