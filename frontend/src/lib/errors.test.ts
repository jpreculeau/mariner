import { describe, it, expect } from "vitest";
import { ApiError } from "./api";
import { errorText, saidByThePage, waitMinutes, waitSeconds } from "./errors";
import { translate, type Lang, type Translate } from "./i18n";

const t =
  (lang: Lang): Translate =>
  (key, values) =>
    translate(lang, key, values);

describe("errorText", () => {
  const refused = new ApiError(
    409,
    "model.ctb is being printed and was left untouched.",
    "print_in_progress",
  );

  it("gives the server's own words in English, which say more", () => {
    expect(errorText(refused, t("en"), "en")).toBe(
      "model.ctb is being printed and was left untouched.",
    );
  });

  it("says in the page's own words that no password is set", () => {
    // The server's are for a script: "open its page in a browser".
    const none = new ApiError(
      401,
      "No password has been chosen for Meepearl yet. Open its page in a browser and choose one.",
      "password_not_set",
    );
    expect(errorText(none, t("en"), "en")).toBe(
      "No password has been chosen yet.",
    );
  });

  it("says it in French by the code the server gave", () => {
    expect(errorText(refused, t("fr"), "fr")).toContain("imprime déjà");
  });

  it("names what is pressed on the page: stop a print, give up one that waits", () => {
    const fr = (code: string) =>
      errorText(new ApiError(409, "In English.", code), t("fr"), "fr");
    expect(fr("print_in_progress")).toContain("arrêtez-la");
    expect(fr("print_just_started")).toContain("a été arrêtée");
    expect(fr("update_print_waiting")).toContain("abandonnez-la");
    expect(t("en")("error.update_print_waiting")).toContain("give it up");
  });

  it("falls back on the server's words for a code it has no French for", () => {
    const other = new ApiError(418, "I am a teapot.", "teapot");
    expect(errorText(other, t("fr"), "fr")).toBe("I am a teapot.");
  });

  it("names the status when the server explained nothing", () => {
    const bare = new ApiError(502, "API error: 502 Bad Gateway");
    expect(errorText(bare, t("en"), "en")).toBe(
      "Something went wrong (error 502).",
    );
    expect(errorText(bare, t("fr"), "fr")).toContain("erreur 502");
  });

  it("says that Meepearl cannot be reached, in the reader's language", () => {
    const down = new ApiError(0, "Meepearl cannot be reached.", "network");
    expect(errorText(down, t("en"), "en")).toContain("cannot be reached");
    expect(errorText(down, t("fr"), "fr")).toContain("injoignable");
    // Also for what a browser throws by itself.
    expect(
      errorText(new TypeError("Failed to fetch"), t("fr"), "fr"),
    ).toContain("injoignable");
  });

  it("makes something readable of anything else", () => {
    expect(errorText("boom", t("en"), "en")).toBe(
      "Something went wrong (error ?).",
    );
  });

  it("says in the page's words what the server words for its log", () => {
    // In English too: "unexpected response: ''" is not for a reader.
    const silent = new ApiError(
      500,
      "The printer returned an unexpected response: ''",
      "printer_error",
    );
    expect(errorText(silent, t("en"), "en")).toBe(
      "The printer did not accept the command. Check that it is switched on, and connected by its cable or the network.",
    );
    const broken = new ApiError(500, "KeyError: 'x'", "internal_error");
    expect(errorText(broken, t("en"), "en")).toBe(
      "Meepearl ran into an error. Its log says more.",
    );
  });

  it.each([
    [
      "passkey_wrong_origin",
      "This was made on another site.",
      "The access key was made at another address than the one Meepearl expects: its public name, with the port set as public_port. Open the page at that address, or set public_port under [internet] in Meepearl's configuration to the port the router listens on, restart Meepearl, and start again.",
    ],
    [
      "passkey_wrong_site",
      "This key was made for another name.",
      "The access key was made for another name than Meepearl's. Start again from its public name.",
    ],
    [
      "passkey_wrong_challenge",
      "This does not answer what was asked.",
      "The access key does not answer what was asked. Start again.",
    ],
    [
      "passkey_wrong_type",
      "This was made for something else.",
      "What the browser sent was made for something else. Start again.",
    ],
    [
      "passkey_key_not_supported",
      "This kind of key is not taken: x.",
      "This device makes a kind of key Meepearl does not take. Try another device.",
    ],
    [
      "passkey_user_not_verified",
      "The device did not check who was there (a finger, a face or its code).",
      "The device did not check who was there (a finger, a face or its code). Use one that does, or set up its lock.",
    ],
    [
      "passkey_malformed",
      "This is not what a browser sends: x.",
      "What the browser sent for the access key cannot be read. Start again.",
    ],
  ])(
    "says in the page's words, with its advice, that %s",
    (code, server, page) => {
      // The server's sentence is bare: the page's goes on to say what to do.
      const refusal = new ApiError(400, server, code);
      expect(errorText(refusal, t("en"), "en")).toBe(page);
    },
  );

  it("says that a printer still moving will take the command in a moment", () => {
    // Resume asked while the plate is still lifting after a pause.
    const busy = new ApiError(
      409,
      "The printer is not ready for this command yet. The printer responded: 'Er N:12652\\r\\n'",
      "printer_busy",
    );
    expect(errorText(busy, t("en"), "en")).toBe(
      "The printer is not ready yet: after a pause it is still lifting the plate. Try again in a few seconds.",
    );
    expect(errorText(busy, t("fr"), "fr")).toBe(
      "L'imprimante n'est pas encore prête\u202f: après une pause, elle finit de relever le plateau. Réessayez dans quelques secondes.",
    );
  });

  describe("a kind of file the printer does not take", () => {
    const refused = new ApiError(
      400,
      "This is not a file the printer can print. Meepearl takes: .ctb, .fdg.",
      "type_not_supported",
    );
    const told = document.createElement("meta");
    told.name = "supported-extensions";

    it("lists the kinds it does take, in French too", () => {
      told.content = ".fdg,.ctb";
      document.head.appendChild(told);
      try {
        expect(errorText(refused, t("fr"), "fr")).toBe(
          "Ce n'est pas un fichier que l'imprimante sait imprimer. Meepearl accepte\u00a0: .ctb, .fdg.",
        );
      } finally {
        told.remove();
      }
    });

    it("keeps to the server's words when the page was not told the kinds", () => {
      expect(errorText(refused, t("fr"), "fr")).toBe(refused.message);
    });
  });

  it("says how long to wait when it is one second", () => {
    const wait = new ApiError(
      429,
      "Too many failed attempts. Try again in 1 second.",
      "too_many_attempts",
    );
    expect(errorText(wait, t("fr"), "fr")).toBe(
      "Trop de tentatives échouées. Réessayez dans 1\u00a0s.",
    );
  });

  it("says how long to wait, in French too", () => {
    const wait = new ApiError(
      429,
      "Too many failed attempts. Try again in 16 seconds.",
      "too_many_attempts",
    );
    expect(errorText(wait, t("fr"), "fr")).toBe(
      "Trop de tentatives échouées. Réessayez dans 16\u00a0s.",
    );
    // A key that was refused counts as well: "attempts", not "passwords".
    expect(errorText(wait, t("en"), "en")).not.toContain("wrong passwords");
    expect(t("en")("error.too_many_attempts", { seconds: 16 })).toBe(
      "Too many failed attempts. Try again in 16 s.",
    );
  });

  it("takes how long to wait from the header, not from the sentence", () => {
    const wait = new ApiError(
      429,
      "Slow down.",
      "too_many_attempts",
      undefined,
      false,
      7,
    );
    expect(errorText(wait, t("fr"), "fr")).toBe(
      "Trop de tentatives échouées. Réessayez dans 7\u00a0s.",
    );
    // In English the page shows the server's own words.
    expect(errorText(wait, t("en"), "en")).toBe("Slow down.");
    expect(waitSeconds(wait)).toBe(7);
  });

  it("prefers the header to the digits of the sentence", () => {
    const wait = new ApiError(
      429,
      "Too many failed attempts. Try again in 3 seconds.",
      "too_many_attempts",
      undefined,
      false,
      9,
    );
    expect(waitSeconds(wait)).toBe(9);
  });

  it("takes how long sign-in is closed from the header, rounded up", () => {
    const closed = (seconds: number) =>
      new ApiError(429, "Closed.", "sign_in_closed", undefined, false, seconds);
    const fr = (e: ApiError) => errorText(e, t("fr"), "fr");
    expect(fr(closed(1500))).toContain("25\u00a0min");
    expect(fr(closed(1501))).toContain("26\u00a0min");
    expect(fr(closed(5))).toContain("1\u00a0min");
    expect(waitMinutes(closed(1500))).toBe(25);
  });

  it("still reads the sentence when there is no header", () => {
    const sentence = new ApiError(
      429,
      "Closed for 58 minutes; it works.",
      "sign_in_closed",
    );
    expect(waitMinutes(sentence)).toBe(58);
    expect(waitSeconds(sentence)).toBeUndefined();
    expect(
      waitSeconds(new ApiError(429, "Nothing here.", "x")),
    ).toBeUndefined();
  });

  it("says for how long signing in from the Internet is closed", () => {
    const closed = new ApiError(
      429,
      "Too many sign-in attempts failed from the Internet. Signing in from there is closed for 58 minutes; it works from the local network.",
      "sign_in_closed",
    );
    expect(errorText(closed, t("fr"), "fr")).toBe(
      "Trop de tentatives de connexion ont échoué depuis Internet. La connexion depuis Internet est fermée pendant 58\u00a0min\u202f; elle reste possible depuis le réseau local.",
    );
    expect(errorText(closed, t("en"), "en")).toBe(closed.message);
  });

  it("tells what a public name is, in the server's words and in French", () => {
    const said = new ApiError(
      409,
      "Access keys need a public name for Meepearl, written like printer.example.org: no https://, no port, and not a number such as 192.168.1.20. Set public_name under [internet] in its configuration, then restart Meepearl.",
      "passkeys_unavailable",
    );
    expect(errorText(said, t("en"), "en")).toBe(said.message);
    expect(t("en")("error.passkeys_unavailable")).toBe(said.message);
    expect(errorText(said, t("fr"), "fr")).toBe(
      "Les clés d'accès exigent un nom public pour Meepearl, écrit comme printer.example.org\u202f: sans https://, sans port, et pas un numéro comme 192.168.1.20. Réglez public_name sous [internet] dans sa configuration, puis redémarrez Meepearl.",
    );
  });

  it("says that it is the password that is closed after too many wrong codes", () => {
    const locked = new ApiError(
      403,
      "Too many wrong one-time codes were sent with the right password: somebody else may know it. Signing in from the Internet with the password is closed until somebody signs in from the local network. An access key still signs in; the other ways out are in the documentation, under Troubleshooting.",
      "code_locked",
    );
    expect(errorText(locked, t("en"), "en")).toBe(locked.message);
    expect(t("en")("error.code_locked")).toBe(locked.message);
    expect(errorText(locked, t("fr"), "fr")).toBe(
      "Trop de codes à usage unique erronés ont été envoyés avec le bon mot de passe\u202f: quelqu'un d'autre le connaît peut-être. La connexion depuis Internet avec le mot de passe est fermée jusqu'à ce que quelqu'un se connecte depuis le réseau local. Une clé d'accès permet toujours de se connecter\u202f; les autres moyens d'en sortir sont dans la documentation, rubrique Dépannage.",
    );
  });
});

describe("the limits in the texts about access keys", () => {
  it("takes the number of keys from the server's sentence, in French", () => {
    const full = new ApiError(
      409,
      "3 access keys are kept, which is the most. Remove one first.",
      "passkeys_full",
    );
    expect(errorText(full, t("fr"), "fr")).toBe(
      "3 clés d'accès sont déjà enregistrées, le maximum. Supprimez-en une d'abord.",
    );
  });

  it("takes the length of a name from the server's sentence, in French", () => {
    const long = new ApiError(
      400,
      "Give a name of at most 12 characters, on one line, without an invisible character.",
      "passkey_name_invalid",
    );
    expect(errorText(long, t("fr"), "fr")).toContain("12 caractères au plus");
  });

  it("tells a French reader that a sign-out was not kept", () => {
    const failure = new ApiError(500, "In English.", "signed_out_not_kept");
    expect(errorText(failure, t("fr"), "fr")).toBe(
      "Ce navigateur est déconnecté, mais Meepearl n'a pas pu l'enregistrer\u202f: le dossier où il garde son mot de passe et ses réglages ne peut pas être écrit. Le disque est peut-être plein ou en lecture seule.",
    );
    expect(errorText(failure, t("en"), "en")).toBe("In English.");
  });

  it("keeps to the server's words when they carry no number", () => {
    const full = new ApiError(409, "Full.", "passkeys_full");
    expect(errorText(full, t("fr"), "fr")).toBe("Full.");
  });

  it("does not write a time for a registration that took too long", () => {
    for (const lang of ["en", "fr"] as const) {
      expect(t(lang)("error.passkey_not_started")).not.toMatch(
        /minutes|cinq|five|\d/,
      );
    }
  });
});

describe("the page's words about access keys, in French", () => {
  it("says that a key is made and used at the public name", () => {
    expect(t("fr")("error.passkeys_not_here")).toBe(
      "Une clé d'accès se crée et s'utilise avec la page ouverte à son nom public en HTTPS, pas à une adresse.",
    );
  });

  it("says what the setting does to the browsers signed in with the code", () => {
    expect(t("fr")("settings.keys.only.on.what")).toContain(
      "Tous les navigateurs connectés depuis Internet avec le mot de passe et le code à usage unique y sont déconnectés pour de bon (sur le réseau local, ils restent connectés). Désactiver ceci plus tard leur permet de se reconnecter, mais ne rétablit aucune session.",
    );
    expect(t("fr")("settings.keys.only.off.what")).toContain(
      "Les navigateurs déconnectés quand ceci a été activé le restent\u202f: il leur faudra se reconnecter.",
    );
  });

  it("gives advice for a device whose key is not taken", () => {
    expect(t("fr")("error.passkey_key_not_supported")).toBe(
      "Cet appareil crée un type de clé que Meepearl n'accepte pas. Essayez-en un autre.",
    );
    expect(t("en")("error.passkey_key_not_supported")).toBe(
      "This device makes a kind of key Meepearl does not take. Try another device.",
    );
  });
});

describe("saidByThePage", () => {
  // The screen that replaces the page says it: a message beside it
  // would say it twice, and stay.
  it.each([
    [401, "login_required"],
    [401, "password_not_set"],
    [503, "state_unavailable"],
  ])("is so for %i %s", (status, code) => {
    expect(saidByThePage(new ApiError(status, "x", code))).toBe(true);
  });

  it.each([
    [401, "wrong_password"],
    [409, "file_in_use"],
    [0, "network"],
  ])("is not for %i %s", (status, code) => {
    expect(saidByThePage(new ApiError(status, "x", code))).toBe(false);
  });

  it("is not for what is no refusal of Meepearl's", () => {
    expect(saidByThePage(new TypeError("Failed to fetch"))).toBe(false);
  });
});
