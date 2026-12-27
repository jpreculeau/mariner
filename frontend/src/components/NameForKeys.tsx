import { Fragment, useId, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { toast } from "@/components/ui/sonner";
import type { PublicName } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { FIELD } from "@/lib/printerModels";

// As the server takes them: what is typed goes into a command.
const A_NAME =
  /^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/;
const A_PROVIDER = /^[a-z0-9]+$/;
const USUAL_PROVIDER = "bookmyname";
// Renewed with thirty days left: fewer than these, and it was not.
const RENEWED_BY_DAYS = 15;
const DAY_MS = 86400_000;

/**
 * What is ready for access keys, and what puts right what is not. Where the
 * page is open at the name already, only what is wrong.
 */
export function NameForKeys({
  state,
  here,
}: {
  state: PublicName;
  here: boolean;
}) {
  const { t, lang } = useI18n();
  const title = useId();
  const { certificate, certificate_ends: ends } = state;
  const name = state.name ?? "";
  const date =
    ends &&
    new Intl.DateTimeFormat(lang, { dateStyle: "long" }).format(ends * 1000);
  const ending = !!ends && ends * 1000 - Date.now() < RENEWED_BY_DAYS * DAY_MS;
  const again = certificate === "untrusted" || ending;
  if (here && !again) return null;
  return (
    <>
      <div className="grid gap-2 text-base leading-relaxed">
        <h3 id={title} className="font-medium">
          {t("settings.keys.state")}
        </h3>
        <ul
          aria-labelledby={title}
          className="grid list-disc gap-2 pl-5 [overflow-wrap:anywhere]"
        >
          <li>
            {certificate === "trusted" && date
              ? t(
                  ending
                    ? "settings.keys.state.ending"
                    : "settings.keys.state.certificate",
                  { date },
                )
              : t(
                  certificate === "untrusted"
                    ? "settings.keys.state.untrusted"
                    : "settings.keys.state.unreachable",
                  { name },
                )}
          </li>
          {!here && (
            <li>
              {t(`settings.keys.state.${state.leads ?? "unknown"}`, {
                name,
                address: state.this_computer ?? "",
              })}
            </li>
          )}
        </ul>
      </div>
      {again && <CommandForName name={name} />}
    </>
  );
}

/** The command that gets the name and its certificate, ready to be copied. */
export function CommandForName({ name: known = "" }: { name?: string }) {
  const { t } = useI18n();
  const id = useId();
  const [name, setName] = useState(known);
  // Which it was the first time is not known: to be said, not supposed.
  const [provider, setProvider] = useState(known ? "" : USUAL_PROVIDER);
  const shown = useRef<HTMLElement>(null);

  const domain = name.trim().toLowerCase();
  const kept = provider.trim().toLowerCase();
  const nameWrong = domain !== "" && !A_NAME.test(domain);
  const providerWrong = kept !== "" && !A_PROVIDER.test(kept);
  // Each of these stays whole where the line is cut.
  const parts =
    A_NAME.test(domain) && A_PROVIDER.test(kept)
      ? [
          "sudo",
          "mariner3d-setup-pi",
          "--only certificate",
          "--domain",
          domain,
          ...(kept === USUAL_PROVIDER ? [] : [`--dns-provider ${kept}`]),
          "--add-backports",
        ]
      : null;

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(parts?.join(" ") ?? "");
      toast.success(t("settings.keys.command.copied"));
    } catch {
      if (shown.current) getSelection()?.selectAllChildren(shown.current);
      toast.error(t("settings.keys.command.notCopied"));
    }
  };

  const field = (
    part: "name" | "dns",
    value: string,
    set: (value: string) => void,
    wrong: boolean,
  ) => (
    <div className="grid gap-1.5">
      <label htmlFor={id + part} className="text-base font-medium">
        {t(`settings.keys.${part}.field`)}
      </label>
      <input
        id={id + part}
        value={value}
        autoComplete="off"
        autoCapitalize="none"
        spellCheck={false}
        placeholder={part === "name" ? "printer.example.org" : undefined}
        aria-invalid={wrong}
        aria-describedby={id + part + "help"}
        onChange={(event) => set(event.target.value)}
        className={FIELD}
      />
      <p
        id={id + part + "help"}
        className={`text-sm leading-relaxed ${wrong ? "text-danger" : "text-muted-foreground"}`}
      >
        {t(`settings.keys.${part}.${wrong ? "wrong" : "help"}`)}
      </p>
    </div>
  );

  return (
    <div className="grid gap-4">
      {field("name", name, setName, nameWrong)}
      {field("dns", provider, setProvider, providerWrong)}
      {parts && (
        <div className="grid justify-items-start gap-2">
          <p className="text-base font-medium">{t("settings.keys.command")}</p>
          <code
            ref={shown}
            className="w-full select-all rounded-md bg-muted px-3 py-2 font-mono text-sm [overflow-wrap:anywhere]"
          >
            {parts.map((part, at) => (
              <Fragment key={at}>
                {at > 0 && " "}
                <span className={part === domain ? "" : "whitespace-nowrap"}>
                  {part}
                </span>
              </Fragment>
            ))}
          </code>
          <Button type="button" variant="secondary" onClick={copy}>
            {t("settings.keys.command.copy")}
          </Button>
          <p className="text-base leading-relaxed text-muted-foreground">
            {t("settings.keys.command.how")}
          </p>
        </div>
      )}
    </div>
  );
}
