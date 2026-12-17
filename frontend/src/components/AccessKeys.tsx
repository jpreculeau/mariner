import { useRef, useState } from "react";
import type { FormEvent } from "react";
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
import { PasswordField } from "@/components/PasswordField";
import { toast } from "@/components/ui/sonner";
import { api, type Passkey, type PasskeysAnswer } from "@/lib/api";
import { errorText, saidByThePage } from "@/lib/errors";
import { useI18n, type TextKey } from "@/lib/i18n";
import { forCreate, supported, toB64url } from "@/lib/webauthn";

const KEY = ["passkeys"];
// Mariner keeps no more than this many.
const MOST = 10;

/** What the browser says when the device does not make the key. */
function deviceRefusal(failure: unknown): TextKey | null {
  if (!(failure instanceof DOMException)) return null;
  if (failure.name === "NotAllowedError") return "settings.keys.cancelled";
  if (failure.name === "InvalidStateError") return "settings.keys.alreadyHere";
  return "settings.keys.failed";
}

const inputClass =
  "flex h-10 w-full rounded-md border border-input bg-background px-3 py-1 text-base shadow-sm ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

/**
 * The access keys of this Mariner: the lock of a phone or computer used
 * in place of the password and the one-time code. Seen and removed from
 * anywhere; made only where the page is open at the public name.
 */
export function AccessKeys() {
  const { t, lang } = useI18n();
  const queryClient = useQueryClient();
  const { data, isError, isLoading } = useQuery({
    queryKey: KEY,
    queryFn: () => api.passkeys(),
    // As it stood when the page was opened: asked again at each visit.
    staleTime: 0,
  });
  const [name, setName] = useState("");
  const [typed, setTyped] = useState("");
  const [waiting, setWaiting] = useState(false);
  const [refused, setRefused] = useState<{
    words: string | null;
    why: unknown;
    said: number;
  } | null>(null);
  const [removing, setRemoving] = useState<Passkey | null>(null);
  const [removeTyped, setRemoveTyped] = useState("");
  const [removeRefused, setRemoveRefused] = useState<{
    words: string | null;
    why: unknown;
    said: number;
  } | null>(null);
  const said = useRef(0);
  const underWay = useRef(false);

  const when = new Intl.DateTimeFormat(lang, {
    dateStyle: "medium",
    timeStyle: "short",
  });

  const format = (at: number) => when.format(new Date(at * 1000));

  const keysNow = (keys: Passkey[]) =>
    queryClient.setQueryData<PasskeysAnswer>(KEY, (was) =>
      was ? { ...was, keys } : was,
    );

  const wording = (
    refusal: { words: string | null; why: unknown } | null,
  ): string | null =>
    !refusal ? null : (refusal.words ?? errorText(refusal.why, t, lang));

  const add = async () => {
    if (underWay.current) return;
    if (!typed) {
      setRefused({
        words: t("settings.keys.password.missing"),
        why: null,
        said: ++said.current,
      });
      return;
    }
    underWay.current = true;
    setRefused(null);
    try {
      const options = await api.startPasskey(typed, name.trim() || undefined);
      setWaiting(true);
      let made: Credential | null;
      try {
        made = await navigator.credentials.create({
          publicKey: forCreate(options),
        });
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
      keysNow(keys);
      setTyped("");
      setName("");
      toast.success(t("settings.keys.added"));
    } catch (failure) {
      const key = deviceRefusal(failure);
      if (key) {
        setRefused({ words: t(key), why: null, said: ++said.current });
      } else if (!saidByThePage(failure)) {
        setRefused({ words: null, why: failure, said: ++said.current });
      }
    } finally {
      underWay.current = false;
    }
  };

  const remove = async () => {
    if (underWay.current || !removing) return;
    if (!removeTyped) {
      setRemoveRefused({
        words: t("settings.keys.password.missing"),
        why: null,
        said: ++said.current,
      });
      return;
    }
    underWay.current = true;
    setRemoveRefused(null);
    try {
      const keys = await api.removePasskey(removeTyped, removing.id);
      keysNow(keys);
      setRemoving(null);
      setRemoveTyped("");
      toast.success(t("settings.keys.removed"));
    } catch (failure) {
      if (!saidByThePage(failure)) {
        setRemoveRefused({ words: null, why: failure, said: ++said.current });
      }
    } finally {
      underWay.current = false;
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
        <p className="text-base text-muted-foreground">
          {t("settings.keys.loading")}
        </p>
      </div>
    );
  }
  if (isError || !data) {
    return (
      <div className="grid gap-4">
        {intro}
        <p className="text-base text-muted-foreground">
          {t("settings.keys.unread")}
        </p>
      </div>
    );
  }
  if (!data.possible) {
    return (
      <div className="grid gap-4">
        {intro}
        <p className="text-base leading-relaxed">
          {t("settings.keys.notPossible")}
        </p>
      </div>
    );
  }

  const canAdd = data.usable_here && supported();
  const full = data.keys.length >= MOST;
  const error = wording(refused);
  const removeError = wording(removeRefused);

  return (
    <div className="grid gap-4">
      {intro}

      {data.keys.length === 0 ? (
        <p className="text-base text-muted-foreground">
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
                  {key.name}
                </span>
                <span className="text-sm text-muted-foreground">
                  <Dated
                    text={t("settings.keys.created", { date: "\u0000" })}
                    at={key.created}
                    format={format}
                  />
                </span>
                <span className="text-sm text-muted-foreground">
                  {key.last_used === null ? (
                    t("settings.keys.neverUsed")
                  ) : (
                    <Dated
                      text={t("settings.keys.lastUsed", { date: "\u0000" })}
                      at={key.last_used}
                      format={format}
                    />
                  )}
                </span>
              </div>
              <Button
                type="button"
                variant="outline"
                aria-label={t("settings.keys.remove.named", {
                  name: key.name,
                })}
                onClick={() => {
                  setRemoveTyped("");
                  setRemoveRefused(null);
                  setRemoving(key);
                }}
              >
                {t("settings.keys.remove")}
              </Button>
            </li>
          ))}
        </ul>
      )}

      {!data.usable_here && (
        <p className="text-base leading-relaxed">
          {t("settings.keys.notHere", { name: data.public_name ?? "" })}
        </p>
      )}
      {data.usable_here && !supported() && (
        <p className="text-base leading-relaxed">
          {t("settings.keys.unsupported")}
        </p>
      )}

      {canAdd && full && (
        <p className="text-base leading-relaxed">{t("settings.keys.full")}</p>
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
              id="access-key-name"
              type="text"
              maxLength={40}
              autoComplete="off"
              placeholder={t("settings.keys.name.placeholder")}
              value={name}
              onChange={(event) => setName(event.target.value)}
              className={inputClass}
            />
          </div>
          <PasswordField
            id="access-key-password"
            label={t("settings.password.current")}
            autoComplete="current-password"
            value={typed}
            error={null}
            onChange={(value) => {
              setTyped(value);
              setRefused(null);
            }}
          />
          {error && (
            <p
              key={refused?.said}
              role="alert"
              className="text-sm leading-relaxed text-danger"
            >
              {error}
            </p>
          )}
          <p aria-live="polite" className="sr-only">
            {waiting ? t("settings.keys.waiting") : ""}
          </p>
          <div>
            <Button type="submit" disabled={waiting}>
              {waiting ? t("settings.keys.waiting") : t("settings.keys.add")}
            </Button>
          </div>
        </form>
      )}

      <Dialog
        open={removing !== null}
        onOpenChange={(open) => {
          if (!open && !underWay.current) setRemoving(null);
        }}
      >
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>
              {t("settings.keys.remove.title", { name: removing?.name ?? "" })}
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
            <DialogFooter className="gap-2 sm:gap-0">
              <Button
                type="button"
                variant="ghost"
                onClick={() => setRemoving(null)}
              >
                {t("common.cancel")}
              </Button>
              <Button type="submit">{t("settings.keys.remove.confirm")}</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}

/** A text with a date in it, the date as a time element. */
function Dated({
  text,
  at,
  format,
}: {
  text: string;
  at: number;
  format: (at: number) => string;
}) {
  const [before, after = ""] = text.split("\u0000");
  return (
    <>
      {before}
      <time dateTime={new Date(at * 1000).toISOString()}>{format(at)}</time>
      {after}
    </>
  );
}
