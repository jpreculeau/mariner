import { useEffect, useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { CommandForName, NameForKeys } from "@/components/NameForKeys";
import { PasswordField } from "@/components/PasswordField";
import { toast } from "@/components/ui/sonner";
import { api, ApiError, type Passkey, type PasskeysAnswer } from "@/lib/api";
import { useAccess } from "@/lib/access";
import { errorText, saidByThePage } from "@/lib/errors";
import { useI18n, type TextKey } from "@/lib/i18n";
import { forCreate, supported, toB64url } from "@/lib/webauthn";

const KEY = ["passkeys"];
// Stands for what is put in its place, to tell the text around it.
const HERE = "\u0000";
const wraps = "h-auto min-h-10 whitespace-normal";

/** What the browser says when the device does not make the key. */
function deviceRefusal(failure: unknown): TextKey | null {
  if (!(failure instanceof DOMException)) return null;
  if (failure.name === "NotAllowedError") return "settings.keys.cancelled";
  if (failure.name === "InvalidStateError") return "settings.keys.alreadyHere";
  return "settings.keys.failed";
}

/** What the device's own call throws: a refusal it words, or nothing more. */
function fromDevice(failure: unknown): DOMException {
  if (
    failure instanceof DOMException &&
    (failure.name === "NotAllowedError" || failure.name === "InvalidStateError")
  ) {
    return failure;
  }
  return new DOMException("", "UnknownError");
}

// Refusals about the password, which belong to its field.
const ABOUT_THE_PASSWORD = new Set([
  "wrong_password",
  "too_many_attempts",
  "password_missing",
]);

type Where = "password" | "name" | "free";
interface Refusal {
  words: string | null;
  why: unknown;
  said: number;
  where: Where;
}

const inputClass =
  "flex h-10 w-full rounded-md border border-input bg-background px-3 py-1 text-base shadow-sm ring-offset-background focus-visible:outline-none focus-visible:ring-2 placeholder:text-muted-foreground focus-visible:ring-ring";

const linkClass = "underline underline-offset-4 [overflow-wrap:anywhere]";

/** Where focus goes when the remove dialog has closed. */
interface AfterClose {
  /** The Remove buttons to try, in this order. */
  keys: string[];
  /** Then the add form's first field, then the "none yet" sentence. */
  page: boolean;
}
const NOWHERE: AfterClose = { keys: [], page: false };

/**
 * The access keys of this Mariner: the lock of a phone or computer used
 * in place of the password and the one-time code. Seen and removed from
 * anywhere; made only where the page is open at the public name.
 */
export function AccessKeys() {
  const { t, lang } = useI18n();
  const { retry } = useAccess();
  const queryClient = useQueryClient();
  const { data, dataUpdatedAt, errorUpdatedAt, isLoading, refetch } = useQuery({
    queryKey: KEY,
    queryFn: () => api.passkeys(),
    // As it stood when the page was opened: asked again at each visit.
    staleTime: 0,
  });
  // Where the name leads and what its certificate is worth.
  const { data: named, isError: nameUnread } = useQuery({
    queryKey: ["publicName"],
    queryFn: () => api.publicName(),
    enabled: data?.possible === true,
    staleTime: 0,
  });
  const [name, setName] = useState("");
  const [typed, setTyped] = useState("");
  // From the submit to the end, and the part of it spent on the device.
  const [adding, setAdding] = useState(false);
  const [waiting, setWaiting] = useState(false);
  const [refused, setRefused] = useState<Refusal | null>(null);
  const [removing, setRemoving] = useState<Passkey | null>(null);
  // The last key the dialog was open for: its title still has a name
  // while it closes.
  const [lastShown, setLastShown] = useState<Passkey | null>(null);
  const [removeTyped, setRemoveTyped] = useState("");
  const [removeBusy, setRemoveBusy] = useState(false);
  const [removeRefused, setRemoveRefused] = useState<Refusal | null>(null);
  // What the setting for the Internet is being changed to: the dialog is
  // open while it is set, and its title still has words while it closes.
  const [changing, setChanging] = useState<boolean | null>(null);
  const [lastChange, setLastChange] = useState(true);
  const [onlyTyped, setOnlyTyped] = useState("");
  const [onlyBusy, setOnlyBusy] = useState(false);
  const [onlyRefused, setOnlyRefused] = useState<Refusal | null>(null);
  const said = useRef(0);
  // Against a second submit in the same tick, before the state is drawn.
  const addUnderWay = useRef(false);
  // The device's own dialog is closed with the page: no key is made that
  // nobody is there to see.
  const asking = useRef<AbortController | null>(null);
  useEffect(() => () => asking.current?.abort(), []);
  const removeUnderWay = useRef(false);
  const onlyUnderWay = useRef(false);
  // The key the dialog is open for now, as a late answer will find it.
  const shown = useRef<string | null>(null);
  const afterClose = useRef<AfterClose>(NOWHERE);
  const focusFull = useRef(false);
  // The key was gone already: when the list is read again and no longer
  // has its button, focus, left on nothing, goes to the add form. Once,
  // at that reading: a later change of the list leaves focus alone.
  const focusAfterRefresh = useRef(false);
  const nameField = useRef<HTMLInputElement>(null);
  const passwordField = useRef<HTMLInputElement>(null);
  const removePasswordField = useRef<HTMLInputElement>(null);
  const onlyPasswordField = useRef<HTMLInputElement>(null);
  const onlySwitch = useRef<HTMLInputElement>(null);
  const none = useRef<HTMLParagraphElement>(null);
  const fullSaid = useRef<HTMLParagraphElement>(null);

  const most = data?.most ?? 10;
  const full = (data?.keys.length ?? 0) >= most;

  // The form is replaced by the sentence that says it is full: focus
  // would be left on what is gone.
  // Its refusal goes with the form, and whatever was refused while the
  // form was away is stale when it returns: it would come back, announced,
  // once a key is removed.
  useEffect(() => {
    setRefused(null);
    if (full && focusFull.current) {
      focusFull.current = false;
      fullSaid.current?.focus();
    }
  }, [full]);

  const readAt = useRef(dataUpdatedAt);
  useEffect(() => {
    const read = readAt.current !== dataUpdatedAt;
    readAt.current = dataUpdatedAt;
    // Single use: dropped at the first reading to settle, whatever came of
    // it (the effect above has taken it already if the list is full).
    focusFull.current = false;
    if (!focusAfterRefresh.current) return;
    focusAfterRefresh.current = false;
    // Not read after all: a reading that succeeds later is another matter.
    if (!read) return;
    const on = document.activeElement;
    if (on && on !== document.body) return;
    (nameField.current ?? none.current)?.focus();
  }, [dataUpdatedAt, errorUpdatedAt]);

  const when = new Intl.DateTimeFormat(lang, {
    dateStyle: "medium",
    timeStyle: "short",
  });

  const format = (at: number) => when.format(new Date(at * 1000));

  const keysNow = (keys: Passkey[]) =>
    queryClient.setQueryData<PasskeysAnswer>(KEY, (was) =>
      was ? { ...was, keys } : was,
    );

  const wording = (refusal: Refusal | null): string | null =>
    !refusal ? null : (refusal.words ?? errorText(refusal.why, t, lang));

  const refuse = (more: Omit<Refusal, "said">) => {
    setRefused({ ...more, said: ++said.current });
    if (more.where === "password") passwordField.current?.focus();
    if (more.where === "name") nameField.current?.focus();
  };

  const add = async () => {
    if (addUnderWay.current) return;
    if (!typed) {
      refuse({
        words: t("settings.keys.password.missing"),
        why: null,
        where: "password",
      });
      return;
    }
    addUnderWay.current = true;
    focusAfterRefresh.current = false;
    focusFull.current = false;
    setAdding(true);
    setRefused(null);
    try {
      // A name of the page's own, dated, where none was given.
      const today = new Intl.DateTimeFormat(lang, {
        dateStyle: "medium",
      }).format(new Date());
      const options = await api.startPasskey(
        typed,
        name.trim() || t("settings.keys.name.default", { date: today }),
      );
      // Mariner's own answer, turned into what the browser takes: said as
      // Mariner's when it cannot be, not as the device's.
      let publicKey: PublicKeyCredentialCreationOptions;
      try {
        publicKey = forCreate(options);
      } catch {
        refuse({ words: t("error.malformed"), why: null, where: "free" });
        return;
      }
      setWaiting(true);
      let made: Credential | null;
      asking.current = new AbortController();
      const { signal } = asking.current;
      try {
        made = await navigator.credentials.create({ publicKey, signal });
      } catch (failure) {
        throw fromDevice(failure);
      } finally {
        setWaiting(false);
      }
      const response = (made as PublicKeyCredential | null)?.response as
        AuthenticatorAttestationResponse | undefined;
      if (!response) throw new DOMException("", "UnknownError");
      const keys = await api.finishPasskey(
        toB64url(response.clientDataJSON),
        toB64url(response.attestationObject),
      );
      focusFull.current = keys.length >= most;
      keysNow(keys);
      setTyped("");
      setName("");
      toast.success(t("settings.keys.added"));
    } catch (failure) {
      // The page went while the device was asked: nothing to say to no one.
      if (asking.current?.signal.aborted) return;
      const key = deviceRefusal(failure);
      if (key) {
        refuse({ words: t(key), why: null, where: "free" });
      } else if (!saidByThePage(failure)) {
        const code = failure instanceof ApiError ? failure.code : undefined;
        if (code === "passkeys_full") {
          // The list changed elsewhere: read again, the form gives way to
          // the sentence that says it is full, and focus follows it.
          focusFull.current = true;
          queryClient.invalidateQueries({ queryKey: KEY });
        }
        refuse({
          words: null,
          why: failure,
          where:
            code && ABOUT_THE_PASSWORD.has(code)
              ? "password"
              : code === "passkey_name_invalid"
                ? "name"
                : "free",
        });
      }
    } finally {
      addUnderWay.current = false;
      setAdding(false);
    }
  };

  const show = (key: Passkey | null) => {
    shown.current = key?.id ?? null;
    if (key) setLastShown(key);
    focusAfterRefresh.current = false;
    setRemoving(key);
    // Nothing of the last time is kept.
    setRemoveTyped("");
    setRemoveRefused(null);
  };

  const cancel = () => {
    if (removeUnderWay.current) return;
    afterClose.current = { keys: removing ? [removing.id] : [], page: false };
    show(null);
  };

  const remove = async () => {
    if (removeUnderWay.current || !removing) return;
    const target = removing;
    if (!removeTyped) {
      setRemoveRefused({
        words: t("settings.keys.password.missing"),
        why: null,
        said: ++said.current,
        where: "password",
      });
      removePasswordField.current?.focus();
      return;
    }
    removeUnderWay.current = true;
    setRemoveBusy(true);
    setRemoveRefused(null);
    const before = data?.keys ?? [];
    try {
      const keys = await api.removePasskey(removeTyped, target.id);
      const at = before.findIndex((key) => key.id === target.id);
      keysNow(keys);
      toast.success(t("settings.keys.removed"));
      // A late answer leaves alone a dialog opened since for another key.
      if (shown.current === target.id) {
        afterClose.current = {
          keys: [before[at + 1]?.id, before[at - 1]?.id].filter(
            (id): id is string => at >= 0 && id !== undefined,
          ),
          page: true,
        };
        show(null);
      }
    } catch (failure) {
      const code = failure instanceof ApiError ? failure.code : undefined;
      if (code === "passkey_not_found") {
        // Gone already, elsewhere: the list is read again, and said so.
        if (shown.current === target.id) {
          afterClose.current = { keys: [target.id], page: true };
          show(null);
        }
        focusAfterRefresh.current = true;
        queryClient.invalidateQueries({ queryKey: KEY });
        toast.notice(t("error.passkey_not_found"));
      } else if (shown.current === target.id && !saidByThePage(failure)) {
        const about = code !== undefined && ABOUT_THE_PASSWORD.has(code);
        setRemoveRefused({
          words: null,
          why: failure,
          said: ++said.current,
          where: about ? "password" : "free",
        });
        if (about) removePasswordField.current?.focus();
      }
    } finally {
      removeUnderWay.current = false;
      setRemoveBusy(false);
    }
  };

  const changeOnly = (to: boolean | null) => {
    if (to !== null) setLastChange(to);
    setChanging(to);
    // Nothing of the last time is kept.
    setOnlyTyped("");
    setOnlyRefused(null);
  };

  const cancelOnly = () => {
    if (onlyUnderWay.current) return;
    changeOnly(null);
  };

  const setOnly = async () => {
    if (onlyUnderWay.current || changing === null) return;
    if (!onlyTyped) {
      setOnlyRefused({
        words: t("settings.keys.password.missing"),
        why: null,
        said: ++said.current,
        where: "password",
      });
      onlyPasswordField.current?.focus();
      return;
    }
    const to = changing;
    onlyUnderWay.current = true;
    setOnlyBusy(true);
    setOnlyRefused(null);
    try {
      const now = await api.setKeysOnly(onlyTyped, to);
      queryClient.setQueryData<PasskeysAnswer>(KEY, now);
      toast.success(
        t(to ? "settings.keys.only.done.on" : "settings.keys.only.done.off"),
      );
      // Whether the password is taken from here may have changed.
      retry();
      changeOnly(null);
    } catch (failure) {
      if (!saidByThePage(failure)) {
        const code = failure instanceof ApiError ? failure.code : undefined;
        const about = code !== undefined && ABOUT_THE_PASSWORD.has(code);
        setOnlyRefused({
          words: null,
          why: failure,
          said: ++said.current,
          where: about ? "password" : "free",
        });
        if (about) onlyPasswordField.current?.focus();
      }
    } finally {
      onlyUnderWay.current = false;
      setOnlyBusy(false);
    }
  };

  const intro = (
    <p className="text-base leading-relaxed text-muted-foreground">
      {t("settings.keys.intro")}
    </p>
  );

  if (isLoading) {
    return (
      <div className="grid gap-4">
        {intro}
        <p role="status" className="text-base text-muted-foreground">
          {t("settings.keys.loading")}
        </p>
      </div>
    );
  }
  // Only without a list to show: a refresh that failed leaves it be.
  if (!data) {
    return (
      <div className="grid gap-4">
        {intro}
        <p role="alert" className="text-base text-muted-foreground">
          {t("settings.keys.unread")}
        </p>
        <div>
          <Button
            type="button"
            variant="outline"
            className={wraps}
            onClick={() => refetch()}
          >
            {t("files.error.retry")}
          </Button>
        </div>
      </div>
    );
  }

  // At home no router changes the port: where the name leads straight to
  // Mariner, the address for the Internet does not open.
  const address =
    (named?.leads === "here" ? named.at_home : null) ?? data.address;
  const canAdd = data.possible && data.usable_here && supported();
  const words = wording(refused);
  const removeWords = wording(removeRefused);
  const removeError = removeRefused?.where === "password" ? removeWords : null;
  const onlyWords = wording(onlyRefused);
  const onlyError = onlyRefused?.where === "password" ? onlyWords : null;
  const onlyOn = data.only_from_internet;
  // Known before asking: with no key kept it cannot be turned on. Left
  // usable when on, to turn it off.
  const needsAKey = !onlyOn && data.keys.length === 0;
  const shownChange = changing ?? lastChange;
  const shownKey = removing ?? lastShown;
  const nameWords = refused?.where === "name" ? words : null;

  return (
    <div className="grid gap-4">
      {intro}

      {data.keys.length === 0 ? (
        <p
          ref={none}
          tabIndex={-1}
          className="text-base text-muted-foreground focus:outline-none"
        >
          {t("settings.keys.none")}
        </p>
      ) : (
        <ul aria-label={t("settings.keys.list")} className="grid gap-2">
          {data.keys.map((key) => (
            <li
              key={key.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-md border p-3"
            >
              <div className="grid gap-0.5">
                <span className="text-base font-medium [overflow-wrap:anywhere]">
                  <bdi>{key.name}</bdi>
                </span>
                <span className="text-sm text-muted-foreground">
                  <Dated
                    text={t("settings.keys.created", { date: HERE })}
                    at={key.created}
                    format={format}
                  />
                </span>
                <span className="text-sm text-muted-foreground">
                  {key.last_used === null ? (
                    t("settings.keys.neverUsed")
                  ) : (
                    <Dated
                      text={t("settings.keys.lastUsed", { date: HERE })}
                      at={key.last_used}
                      format={format}
                    />
                  )}
                </span>
              </div>
              <Button
                type="button"
                variant="outline"
                className={wraps}
                data-key-remove={key.id}
                aria-label={t("settings.keys.remove.named", {
                  name: key.name,
                })}
                onClick={() => show(key)}
              >
                {t("settings.keys.remove")}
              </Button>
            </li>
          ))}
        </ul>
      )}

      {!data.possible && (
        <p className="text-base leading-relaxed">
          {t("settings.keys.notPossible")}
        </p>
      )}
      {data.possible && !data.usable_here && (
        <p className="text-base leading-relaxed [overflow-wrap:anywhere]">
          {address ? (
            <Placed text={t("settings.keys.notHere", { name: HERE })}>
              <a href={`${address}/settings`} className={linkClass}>
                {address}
              </a>
            </Placed>
          ) : (
            t("settings.keys.notHere.noName")
          )}
        </p>
      )}
      {!data.possible && <CommandForName />}
      {named?.name && <NameForKeys state={named} here={data.usable_here} />}
      {nameUnread && (
        <p className="text-base leading-relaxed text-muted-foreground">
          {t("settings.keys.state.unread")}
        </p>
      )}
      {data.possible && data.usable_here && !supported() && (
        <p className="text-base leading-relaxed">
          {t(
            window.isSecureContext === false
              ? "settings.keys.notSecure"
              : "settings.keys.unsupported",
          )}
        </p>
      )}

      {canAdd && full && (
        <p
          ref={fullSaid}
          tabIndex={-1}
          className="text-base leading-relaxed focus:outline-none"
        >
          {t("settings.keys.full", { count: most })}
        </p>
      )}
      {canAdd && !full && (
        <form
          noValidate
          className="grid gap-4"
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            add();
          }}
        >
          <div className="grid gap-1.5">
            <label htmlFor="access-key-name" className="text-sm font-medium">
              {t("settings.keys.name")}
            </label>
            <input
              ref={nameField}
              id="access-key-name"
              type="text"
              autoComplete="off"
              placeholder={t("settings.keys.name.placeholder")}
              value={name}
              aria-invalid={nameWords !== null}
              aria-describedby={nameWords ? "access-key-name-error" : undefined}
              onChange={(event) => {
                setName(event.target.value);
                if (refused?.where === "name") setRefused(null);
              }}
              className={inputClass}
            />
            {nameWords && (
              <p
                key={refused?.said}
                id="access-key-name-error"
                role="alert"
                className="text-sm leading-relaxed text-danger"
              >
                {nameWords}
              </p>
            )}
          </div>
          <PasswordField
            ref={passwordField}
            id="access-key-password"
            label={t("settings.password.current")}
            autoComplete="current-password"
            value={typed}
            error={refused?.where === "password" ? words : null}
            errorSaid={refused?.said}
            onChange={(value) => {
              setTyped(value);
              setRefused(null);
            }}
          />
          {refused?.where === "free" && words && (
            <p
              key={refused.said}
              role="alert"
              className="text-sm leading-relaxed text-danger"
            >
              {words}
              {data.address &&
                refused.why instanceof ApiError &&
                refused.why.code === "passkey_wrong_origin" && (
                  <>
                    {" "}
                    <Placed
                      text={t("settings.keys.wrongOrigin.open", { name: HERE })}
                    >
                      <a
                        href={`${data.address}/settings`}
                        className={linkClass}
                      >
                        {data.address}
                      </a>
                    </Placed>
                  </>
                )}
            </p>
          )}
          <div className="flex flex-col">
            {/* Kept in the page, empty: a reader hears what is put in it. */}
            <p
              aria-live="polite"
              className={`min-h-0 text-sm text-muted-foreground${waiting ? " mb-2" : ""}`}
            >
              {waiting ? t("settings.keys.waiting") : ""}
            </p>
            <div>
              <Button
                type="submit"
                className={wraps}
                aria-disabled={adding || undefined}
              >
                {t("settings.keys.add")}
              </Button>
            </div>
          </div>
        </form>
      )}

      {/* Still there, to be turned off, when keys can no longer be made
          and it is on: it is in force all the same. */}
      {(data.possible || onlyOn) && (
        <div className="grid gap-2 rounded-md border p-3">
          <div className="flex items-start gap-3">
            <input
              ref={onlySwitch}
              id="access-key-only"
              type="checkbox"
              // What the server says, and nothing else: a click asks.
              checked={onlyOn}
              aria-describedby={
                needsAKey
                  ? "access-key-only-help access-key-only-need"
                  : "access-key-only-help"
              }
              aria-disabled={needsAKey || undefined}
              onChange={() => {
                if (!needsAKey) changeOnly(!onlyOn);
              }}
              className="mt-1 h-5 w-5 shrink-0 accent-primary ring-offset-card focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 aria-disabled:opacity-50"
            />
            <div className="min-w-0">
              <label htmlFor="access-key-only" className="font-medium">
                {t("settings.keys.only.label")}
              </label>
              <p
                id="access-key-only-help"
                className="text-sm leading-relaxed text-muted-foreground"
              >
                {t("settings.keys.only.help")}
              </p>
            </div>
          </div>
          {needsAKey && (
            <p
              id="access-key-only-need"
              className="text-sm leading-relaxed text-muted-foreground"
            >
              {t("settings.keys.only.needKey")}
            </p>
          )}
        </div>
      )}

      <Dialog
        open={changing !== null}
        onOpenChange={(open) => {
          // Not while the request is under way: the answer would have
          // no dialog to land in.
          if (!open) cancelOnly();
        }}
      >
        <DialogContent
          className="sm:max-w-md"
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            // The switch goes with the setting where keys can no longer
            // be made: focus goes to the first thing that is left.
            (
              onlySwitch.current ??
              document.querySelector<HTMLElement>("[data-key-remove]") ??
              none.current ??
              document.getElementById("content")
            )?.focus();
          }}
        >
          <DialogHeader>
            <DialogTitle>
              {t(
                shownChange
                  ? "settings.keys.only.on.title"
                  : "settings.keys.only.off.title",
              )}
            </DialogTitle>
            <DialogDescription>
              {t(
                shownChange
                  ? "settings.keys.only.on.what"
                  : "settings.keys.only.off.what",
              )}
            </DialogDescription>
          </DialogHeader>
          <form
            noValidate
            className="grid gap-4"
            onSubmit={(event: FormEvent) => {
              event.preventDefault();
              setOnly();
            }}
          >
            <PasswordField
              ref={onlyPasswordField}
              id="access-key-only-password"
              label={t("settings.password.current")}
              autoComplete="current-password"
              value={onlyTyped}
              error={onlyError}
              errorSaid={onlyRefused?.said}
              onChange={(value) => {
                setOnlyTyped(value);
                setOnlyRefused(null);
              }}
            />
            {onlyRefused?.where === "free" && onlyWords && (
              <p
                key={onlyRefused.said}
                role="alert"
                className="text-sm leading-relaxed text-danger"
              >
                {onlyWords}
              </p>
            )}
            <div className="flex flex-col">
              <p
                aria-live="polite"
                className={`min-h-0 text-sm text-muted-foreground${onlyBusy ? " mb-2" : ""}`}
              >
                {onlyBusy ? t("settings.keys.only.saving") : ""}
              </p>
              <DialogFooter className="gap-2 sm:gap-0">
                <Button
                  type="button"
                  variant="ghost"
                  className={wraps}
                  aria-disabled={onlyBusy || undefined}
                  onClick={cancelOnly}
                >
                  {t("common.cancel")}
                </Button>
                <Button
                  type="submit"
                  className={wraps}
                  aria-disabled={onlyBusy || undefined}
                >
                  {t(
                    shownChange
                      ? "settings.keys.only.on.confirm"
                      : "settings.keys.only.off.confirm",
                  )}
                </Button>
              </DialogFooter>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog
        open={removing !== null}
        onOpenChange={(open) => {
          // Not while the request is under way: the answer would have
          // no dialog to land in.
          if (!open) cancel();
        }}
      >
        <DialogContent
          className="sm:max-w-md"
          onCloseAutoFocus={(event) => {
            const plan = afterClose.current;
            afterClose.current = NOWHERE;
            const buttons = Array.from(
              document.querySelectorAll<HTMLElement>("[data-key-remove]"),
            );
            let target: HTMLElement | null = null;
            for (const id of plan.keys) {
              target =
                buttons.find((one) => one.dataset.keyRemove === id) ?? null;
              if (target) break;
            }
            if (!target && plan.page) {
              target = nameField.current ?? none.current;
            }
            if (target) {
              event.preventDefault();
              target.focus();
            }
          }}
        >
          <DialogHeader>
            <DialogTitle>
              <Placed text={t("settings.keys.remove.title", { name: HERE })}>
                <bdi className="[overflow-wrap:anywhere]">
                  {shownKey?.name ?? ""}
                </bdi>
              </Placed>
            </DialogTitle>
            <DialogDescription>
              {t("settings.keys.remove.what")}
            </DialogDescription>
          </DialogHeader>
          <form
            noValidate
            className="grid gap-4"
            onSubmit={(event: FormEvent) => {
              event.preventDefault();
              remove();
            }}
          >
            <PasswordField
              ref={removePasswordField}
              id="access-key-remove-password"
              label={t("settings.password.current")}
              autoComplete="current-password"
              value={removeTyped}
              error={removeError}
              errorSaid={removeRefused?.said}
              onChange={(value) => {
                setRemoveTyped(value);
                setRemoveRefused(null);
              }}
            />
            {removeRefused?.where === "free" && removeWords && (
              <p
                key={removeRefused.said}
                role="alert"
                className="text-sm leading-relaxed text-danger"
              >
                {removeWords}
              </p>
            )}
            <div className="flex flex-col">
              <p
                aria-live="polite"
                className={`min-h-0 text-sm text-muted-foreground${removeBusy ? " mb-2" : ""}`}
              >
                {removeBusy ? t("settings.keys.removing") : ""}
              </p>
              <DialogFooter className="gap-2 sm:gap-0">
                <Button
                  type="button"
                  variant="ghost"
                  className={wraps}
                  aria-disabled={removeBusy || undefined}
                  onClick={cancel}
                >
                  {t("common.cancel")}
                </Button>
                <Button
                  type="submit"
                  className={wraps}
                  aria-disabled={removeBusy || undefined}
                >
                  {t("settings.keys.remove.confirm")}
                </Button>
              </DialogFooter>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}

/** A text with something in it: put where the text has its mark. */
function Placed({ text, children }: { text: string; children: ReactNode }) {
  const [before, after = ""] = text.split(HERE);
  return (
    <>
      {before}
      {children}
      {after}
    </>
  );
}

/** A text with a date in it, the date as a time element. */
function Dated({
  text,
  at,
  format,
}: {
  text: string;
  at: unknown;
  format: (at: number) => string;
}) {
  const date =
    typeof at === "number" && Number.isFinite(at) ? new Date(at * 1000) : null;
  // Not a date that can be told: the text stands without one.
  if (!date || Number.isNaN(date.getTime())) {
    return <>{text.split(HERE).join("").trim()}</>;
  }
  return (
    <Placed text={text}>
      <time dateTime={date.toISOString()}>{format(at as number)}</time>
    </Placed>
  );
}
