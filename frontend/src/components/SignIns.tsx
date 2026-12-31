import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useI18n, type TextKey } from "@/lib/i18n";

const KNOWN: Record<string, TextKey> = {
  signed_in: "journal.signed_in",
  wrong_password: "journal.wrong_password",
  wrong_code: "journal.wrong_code",
  code_locked: "journal.code_locked",
  sign_in_closed: "journal.sign_in_closed",
  password_chosen: "journal.password_chosen",
  password_changed: "journal.password_changed",
  code_set: "journal.code_set",
  code_removed: "journal.code_removed",
  passkey_signed_in: "journal.passkey_signed_in",
  passkey_refused: "journal.passkey_refused",
  passkey_copied: "journal.passkey_copied",
  passkeys_only_on: "journal.passkeys_only_on",
  passkeys_only_off: "journal.passkeys_only_off",
  passkey_added: "journal.passkey_added",
  passkey_removed: "journal.passkey_removed",
  app_key_given: "journal.app_key_given",
  app_key_removed: "journal.app_key_removed",
  password_reset_cli: "journal.password_reset_cli",
  code_reset_cli: "journal.code_reset_cli",
  passkeys_reset_cli: "journal.passkeys_reset_cli",
};

/**
 * The last sign-ins and attempts Meepearl remembers: for its owner to see
 * that somebody has been at the door.
 */
export function SignIns() {
  const { t, lang } = useI18n();
  const { data, isError, isLoading } = useQuery({
    // Not under the key of who is signed in: it goes with the rest when
    // the page is signed out of.
    queryKey: ["journal"],
    queryFn: () => api.journal(),
    // As it stood when the page was opened: asked again at each visit.
    staleTime: 0,
  });

  if (isLoading) {
    return (
      <p className="text-base text-muted-foreground">{t("journal.loading")}</p>
    );
  }
  if (isError || !data) {
    return (
      <p className="text-base text-muted-foreground">{t("journal.unread")}</p>
    );
  }

  const when = new Intl.DateTimeFormat(lang, {
    dateStyle: "medium",
    timeStyle: "short",
  });
  const tried = data.wrong_since_last_visit;
  const codes = data.wrong_codes_since_last_visit;

  return (
    <div className="grid gap-4">
      {codes > 0 && (
        <p className="text-base font-medium leading-relaxed text-danger">
          {t(codes === 1 ? "signIn.triedCodes.one" : "signIn.triedCodes.many", {
            count: String(codes),
          })}
        </p>
      )}
      {tried > 0 && (
        <p className="text-base font-medium leading-relaxed">
          {t(
            data.wrong_since_last_visit_or_more
              ? "journal.tried.more"
              : tried === 1
                ? "journal.tried.one"
                : "journal.tried.many",
            { count: String(tried) },
          )}
        </p>
      )}
      {tried === 0 && data.wrong_since_last_visit_or_more && (
        // The count was lost altogether: said, since the notice at sign-in
        // sends the reader here.
        <p className="text-base font-medium leading-relaxed">
          {t("journal.tried.lost")}
        </p>
      )}
      {data.entries.length === 0 ? (
        <p className="text-base text-muted-foreground">{t("journal.none")}</p>
      ) : (
        <div className="overflow-x-auto">
          <table
            aria-label={t("journal.caption")}
            className="w-full border-collapse text-left text-sm"
          >
            <thead>
              <tr className="border-b">
                <th scope="col" className="py-2 pr-4 font-medium">
                  {t("journal.when")}
                </th>
                <th scope="col" className="py-2 pr-4 font-medium">
                  {t("journal.what")}
                </th>
                <th scope="col" className="py-2 font-medium">
                  {t("journal.where")}
                </th>
              </tr>
            </thead>
            <tbody>
              {data.entries.map((entry, index) => (
                <tr key={`${entry.at}-${index}`} className="border-b">
                  <td className="py-2 pr-4 align-top">
                    <time dateTime={new Date(entry.at * 1000).toISOString()}>
                      {when.format(new Date(entry.at * 1000))}
                    </time>
                  </td>
                  <td className="py-2 pr-4 align-top">
                    {entry.what === "passkey_copied" && (
                      // Not by colour alone: said in words too.
                      <>
                        <strong className="font-medium text-danger">
                          {t("journal.check")}
                        </strong>{" "}
                      </>
                    )}
                    {KNOWN[entry.what] ? t(KNOWN[entry.what]) : entry.what}
                    {(entry.count ?? 1) > 1 &&
                      t("journal.times", { count: String(entry.count) })}
                  </td>
                  <td className="py-2 align-top [overflow-wrap:anywhere]">
                    {entry.from === "terminal"
                      ? t("journal.terminal")
                      : t(
                          entry.internet ? "journal.internet" : "journal.local",
                          {
                            address: entry.from,
                          },
                        )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
