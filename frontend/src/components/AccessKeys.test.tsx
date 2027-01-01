import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import {
  act,
  cleanup,
  render,
  screen,
  fireEvent,
  waitFor,
  within,
} from "@testing-library/react";
import {
  QueryClient,
  QueryClientProvider,
  focusManager,
} from "@tanstack/react-query";
import { AccessKeys } from "./AccessKeys";
import {
  api,
  ApiError,
  type Passkey,
  type PublicName,
  type PasskeysAnswer,
} from "@/lib/api";
import { toast } from "@/components/ui/sonner";
import { AccessContext, type AccessState } from "@/lib/access";

vi.mock("@/components/ui/sonner", () => ({
  // The shape of the real one: an object, that is not called itself.
  toast: {
    error: vi.fn(),
    success: vi.fn(),
    notice: vi.fn(),
    dismiss: vi.fn(),
  },
}));

const CREATED = Date.UTC(2026, 10, 13, 9, 30) / 1000;
const USED = Date.UTC(2026, 11, 2, 18, 5) / 1000;

const phone: Passkey = {
  id: "k1",
  name: "My phone",
  created: CREATED,
  last_used: USED,
};
const laptop: Passkey = {
  id: "k2",
  name: "Laptop",
  created: CREATED,
  last_used: null,
};

const answer = (more: Partial<PasskeysAnswer> = {}): PasskeysAnswer => ({
  possible: true,
  usable_here: true,
  public_name: "meepearl.example",
  address: "https://meepearl.example",
  keys: [],
  only_from_internet: false,
  most: 10,
  name_at_most: 40,
  ...more,
});

const OPTIONS = {
  challenge: "AQID",
  rp: { id: "meepearl.example", name: "Meepearl" },
  user: { id: "BAUG", name: "meepearl", displayName: "Meepearl" },
  pubKeyCredParams: [{ type: "public-key", alg: -7 }],
  excludeCredentials: [{ type: "public-key", id: "-__-" }],
};

function browserCan(create: unknown) {
  vi.stubGlobal("PublicKeyCredential", function () {});
  Object.defineProperty(navigator, "credentials", {
    value: create === undefined ? undefined : { create },
    configurable: true,
  });
}

const named = (more: Partial<PublicName> = {}): PublicName => ({
  name: "meepearl.example",
  at_home: "https://meepearl.example:5443",
  leads: "elsewhere",
  this_computer: "192.168.1.20",
  certificate: "trusted",
  certificate_ends: Date.now() / 1000 + 60 * 86400,
  ...more,
});

const retry = vi.fn();
const access: AccessState = {
  access: "in",
  retry,
  failure: null,
  signedOutUnasked: false,
  fromInternet: false,
  codeSet: false,
  keysSet: true,
  keysHere: true,
  passwordHere: true,
  hostCommands: true,
  choosePassword: vi.fn(),
  signIn: vi.fn(),
  signInWithKey: vi.fn(),
  signOut: vi.fn(),
};

const renderIt = () =>
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <AccessContext.Provider value={access}>
        <AccessKeys />
      </AccessContext.Provider>
    </QueryClientProvider>,
  );

const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

const made = () => ({
  response: {
    clientDataJSON: new Uint8Array([1, 2, 3]).buffer,
    attestationObject: new Uint8Array([0xfb, 0xff, 0xfe]).buffer,
  },
});

const add = () =>
  fireEvent.click(screen.getByRole("button", { name: "Add an access key" }));

describe("AccessKeys", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.mocked(toast.success).mockClear();
    vi.mocked(toast.notice).mockClear();
    retry.mockClear();
    browserCan(vi.fn());
    vi.spyOn(api, "publicName").mockResolvedValue(named());
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("says what an access key is, and that signing in with it is possible", async () => {
    vi.spyOn(api, "passkeys").mockResolvedValue(answer());
    renderIt();
    expect(
      await screen.findByText(/fingerprint, face or unlock code/),
    ).toBeVisible();
    expect(screen.queryByText(/not available yet/)).toBeNull();
    expect(
      screen.getByText(/instead of the password and the one-time code/),
    ).toBeVisible();
  });

  it("gives the address that opens from where the name leads", async () => {
    vi.spyOn(api, "passkeys").mockResolvedValue(
      answer({ usable_here: false, address: "https://meepearl.example" }),
    );
    for (const [leads, address] of [
      ["here", "https://meepearl.example:5443"],
      ["elsewhere", "https://meepearl.example"],
    ] as const) {
      vi.spyOn(api, "publicName").mockResolvedValue(named({ leads }));
      renderIt();
      expect(await screen.findByText("What is ready")).toBeVisible();
      expect(screen.getByRole("link", { name: address })).toHaveAttribute(
        "href",
        `${address}/settings/access`,
      );
      expect(screen.getAllByRole("link")).toHaveLength(1);
      cleanup();
    }
  });

  it("says that what is ready could not be found out", async () => {
    vi.spyOn(api, "passkeys").mockResolvedValue(answer({ usable_here: false }));
    vi.spyOn(api, "publicName").mockRejectedValue(new Error("away"));
    renderIt();
    expect(await screen.findByText(/could not be found out/)).toBeVisible();
  });

  it("asks nothing of a name where there is none", async () => {
    vi.spyOn(api, "passkeys").mockResolvedValue(
      answer({ possible: false, usable_here: false, public_name: null }),
    );
    renderIt();
    await screen.findByLabelText("Name for Meepearl");
    expect(api.publicName).not.toHaveBeenCalled();
  });

  it("says that it needs a public name, and what gets one", async () => {
    vi.spyOn(api, "passkeys").mockResolvedValue(
      answer({
        possible: false,
        usable_here: false,
        public_name: null,
        address: null,
      }),
    );
    renderIt();
    expect(
      await screen.findByText(/needs a public name for Meepearl/),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByLabelText("Name for Meepearl")).toBeVisible();
    expect(screen.queryByLabelText("Password")).toBeNull();
  });

  it("lists the keys but cannot add one when not opened at the public name", async () => {
    vi.spyOn(api, "passkeys").mockResolvedValue(
      answer({ usable_here: false, keys: [phone] }),
    );
    renderIt();
    expect(await screen.findByText("My phone")).toBeInTheDocument();
    expect(screen.getByText(/https:\/\/meepearl\.example/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Remove/ })).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Add an access key" }),
    ).toBeNull();
  });

  it("lists the keys but cannot add one in a browser without access keys", async () => {
    browserCan(undefined);
    vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [phone] }));
    renderIt();
    expect(await screen.findByText("My phone")).toBeInTheDocument();
    expect(
      screen.getByText(/This browser cannot make access keys/),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Add an access key" }),
    ).toBeNull();
  });

  it("says when there is none", async () => {
    vi.spyOn(api, "passkeys").mockResolvedValue(answer());
    renderIt();
    expect(await screen.findByText("No access key yet.")).toBeInTheDocument();
    expect(screen.queryByRole("list")).toBeNull();
  });

  it("lists each key with its name and its dates", async () => {
    vi.spyOn(api, "passkeys").mockResolvedValue(
      answer({ keys: [phone, laptop] }),
    );
    renderIt();
    const list = await screen.findByRole("list", { name: "Your access keys" });
    const items = within(list).getAllByRole("listitem");
    expect(items).toHaveLength(2);
    expect(items[0]).toHaveTextContent("My phone");
    expect(items[0]).toHaveTextContent(/Added .*2026/);
    expect(items[0]).toHaveTextContent(/Last used .*2026/);
    expect(items[0].querySelectorAll("time")).toHaveLength(2);
    expect(items[1]).toHaveTextContent("Laptop");
    expect(items[1]).toHaveTextContent("Never used");
    expect(
      within(items[1]).getByRole("button", {
        name: "Remove the access key “Laptop”",
      }),
    ).toBeInTheDocument();
  });

  it("says when the keys could not be read", async () => {
    vi.spyOn(api, "passkeys").mockRejectedValue(new ApiError(500, "x"));
    renderIt();
    expect(
      await screen.findByText("The access keys could not be read."),
    ).toBeInTheDocument();
  });

  describe("adding", () => {
    it("asks the device, then tells Meepearl what it made", async () => {
      const create = vi.fn().mockResolvedValue(made());
      browserCan(create);
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      const start = vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      const finish = vi.spyOn(api, "finishPasskey").mockResolvedValue([phone]);
      renderIt();
      await screen.findByText("No access key yet.");
      const name = screen.getByLabelText("Name of the key (optional)");
      expect(name).not.toHaveAttribute("maxlength");
      expect(name).toHaveAttribute("placeholder", "My phone");
      type("Name of the key (optional)", "  My phone ");
      type("Current password", "correct horse battery");
      add();
      await waitFor(() => expect(finish).toHaveBeenCalled());
      expect(start).toHaveBeenCalledWith("correct horse battery", "My phone");
      // The browser got bytes, not text.
      const given = create.mock.calls[0][0].publicKey;
      expect(given.challenge).toBeInstanceOf(ArrayBuffer);
      expect(given.rp).toEqual(OPTIONS.rp);
      expect(finish).toHaveBeenCalledWith("AQID", "-__-");
      expect(await screen.findByText("My phone")).toBeInTheDocument();
      expect(toast.success).toHaveBeenCalledWith("The access key was added.");
      expect(screen.getByLabelText("Current password")).toHaveValue("");
    });

    it("sends a dated default name when there is none", async () => {
      browserCan(vi.fn().mockResolvedValue(made()));
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      const start = vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      vi.spyOn(api, "finishPasskey").mockResolvedValue([phone]);
      renderIt();
      await screen.findByText("No access key yet.");
      type("Current password", "pw");
      add();
      await waitFor(() =>
        expect(start).toHaveBeenCalledWith(
          "pw",
          expect.stringMatching(
            new RegExp(`^Key added .*${new Date().getFullYear()}`),
          ),
        ),
      );
    });

    it("waits for the device, and says so", async () => {
      let done: (value: unknown) => void = () => {};
      browserCan(vi.fn().mockReturnValue(new Promise((r) => (done = r))));
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      vi.spyOn(api, "finishPasskey").mockResolvedValue([phone]);
      renderIt();
      await screen.findByText("No access key yet.");
      type("Current password", "pw");
      add();
      const live = document.querySelector('[aria-live="polite"]');
      await waitFor(() =>
        expect(live).toHaveTextContent("Waiting for the device…"),
      );
      expect(live).not.toHaveClass("sr-only");
      // The button keeps its name and its focus: it is only marked busy.
      const busy = screen.getByRole("button", { name: "Add an access key" });
      expect(busy).toHaveAttribute("aria-disabled", "true");
      expect(busy).not.toBeDisabled();
      done(made());
      await screen.findByText("My phone");
      expect(
        screen.getByRole("button", { name: "Add an access key" }),
      ).not.toHaveAttribute("aria-disabled", "true");
    });

    it.each([
      [
        "NotAllowedError",
        "Cancelled, refused by the browser, or the device took too long.",
      ],
      [
        "InvalidStateError",
        "This device already holds an access key for Meepearl.",
      ],
      ["SecurityError", "The device could not make the key."],
    ])(
      "words the refusal %s without the browser's own text",
      async (name, words) => {
        browserCan(
          vi.fn().mockRejectedValue(new DOMException("raw browser text", name)),
        );
        vi.spyOn(api, "passkeys").mockResolvedValue(answer());
        vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
        const finish = vi.spyOn(api, "finishPasskey");
        renderIt();
        await screen.findByText("No access key yet.");
        type("Current password", "pw");
        add();
        const alert = await screen.findByRole("alert");
        expect(alert).toHaveTextContent(words);
        expect(alert).not.toHaveTextContent("raw browser text");
        expect(finish).not.toHaveBeenCalled();
        expect(
          screen.getByRole("button", { name: "Add an access key" }),
        ).not.toHaveAttribute("aria-disabled", "true");
      },
    );

    it("says by the form that the password is wrong, asking nothing of the device", async () => {
      const create = vi.fn();
      browserCan(create);
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      vi.spyOn(api, "startPasskey").mockRejectedValue(
        new ApiError(403, "This is not the password.", "wrong_password"),
      );
      renderIt();
      await screen.findByText("No access key yet.");
      type("Current password", "wrong");
      add();
      expect(await screen.findByRole("alert")).toHaveTextContent(
        "This is not the password.",
      );
      expect(create).not.toHaveBeenCalled();
      expect(toast.success).not.toHaveBeenCalled();
    });

    it("asks for the password before sending anything", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      const start = vi.spyOn(api, "startPasskey");
      renderIt();
      await screen.findByText("No access key yet.");
      add();
      expect(await screen.findByRole("alert")).toHaveTextContent(
        "Type the password.",
      );
      expect(start).not.toHaveBeenCalled();
    });

    it("says what Meepearl refused after the device made the key", async () => {
      browserCan(vi.fn().mockResolvedValue(made()));
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      vi.spyOn(api, "finishPasskey").mockRejectedValue(
        new ApiError(400, "Not the same site.", "passkey_wrong_origin"),
      );
      renderIt();
      await screen.findByText("No access key yet.");
      type("Current password", "pw");
      add();
      // The page's own words, which say what to do: the server's are bare.
      expect(await screen.findByRole("alert")).toHaveTextContent(
        "The access key was made at another address than the one Meepearl expects: its public name, with the port set as public_port. Open the page at that address, or set public_port under [internet] in Meepearl's configuration to the port the router listens on, restart Meepearl, and start again.",
      );
    });

    it("shows the address Meepearl expects when the key was made at another", async () => {
      browserCan(vi.fn().mockResolvedValue(made()));
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({ address: "https://printer.example.org:8443" }),
      );
      vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      vi.spyOn(api, "finishPasskey").mockRejectedValue(
        new ApiError(400, "Not the same site.", "passkey_wrong_origin"),
      );
      renderIt();
      await screen.findByText("No access key yet.");
      type("Current password", "pw");
      add();
      const alert = await screen.findByRole("alert");
      expect(alert).toHaveTextContent(
        "The address Meepearl expects: https://printer.example.org:8443",
      );
      expect(screen.getAllByRole("alert")).toHaveLength(1);
      expect(
        within(alert).getByRole("link", {
          name: "https://printer.example.org:8443",
        }),
      ).toHaveAttribute(
        "href",
        "https://printer.example.org:8443/settings/access",
      );
    });

    it("keeps the sentence alone for a wrong address when none is known", async () => {
      browserCan(vi.fn().mockResolvedValue(made()));
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ address: null }));
      vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      vi.spyOn(api, "finishPasskey").mockRejectedValue(
        new ApiError(400, "Not the same site.", "passkey_wrong_origin"),
      );
      renderIt();
      await screen.findByText("No access key yet.");
      type("Current password", "pw");
      add();
      const alert = await screen.findByRole("alert");
      expect(alert).not.toHaveTextContent("The address Meepearl expects");
      expect(
        within(alert)
          .getAllByRole("link")
          .map((link) => link.textContent),
      ).toEqual(["What to do?"]);
    });

    it("shows no address link for another refusal, even when the address is known", async () => {
      browserCan(vi.fn().mockResolvedValue(made()));
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({ address: "https://printer.example.org:8443" }),
      );
      vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      vi.spyOn(api, "finishPasskey").mockRejectedValue(
        new ApiError(400, "Not the same site.", "passkey_wrong_site"),
      );
      renderIt();
      await screen.findByText("No access key yet.");
      type("Current password", "pw");
      add();
      const alert = await screen.findByRole("alert");
      expect(alert).not.toHaveTextContent("The address Meepearl expects");
      expect(
        within(alert)
          .getAllByRole("link")
          .map((link) => link.textContent),
      ).toEqual(["What to do?"]);
    });

    it("gives no form at ten keys", async () => {
      const ten = Array.from({ length: 10 }, (_, i) => ({
        ...phone,
        id: `k${i}`,
        name: `Key ${i}`,
      }));
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: ten }));
      renderIt();
      expect(await screen.findByText("Key 9")).toBeInTheDocument();
      expect(screen.getByText(/Remove one to add another/)).toBeInTheDocument();
      expect(
        screen.queryByRole("button", { name: "Add an access key" }),
      ).toBeNull();
      expect(screen.queryByLabelText("Current password")).toBeNull();
    });
  });

  describe("removing", () => {
    const open = async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({ keys: [phone, laptop] }),
      );
      renderIt();
      await screen.findByText("Laptop");
      fireEvent.click(
        screen.getByRole("button", { name: "Remove the access key “Laptop”" }),
      );
      return screen.findByRole("dialog");
    };

    it("asks to confirm, names the key, asks the password, then refreshes the list", async () => {
      const remove = vi.spyOn(api, "removePasskey").mockResolvedValue([phone]);
      const dialog = await open();
      expect(within(dialog).getByRole("heading")).toHaveTextContent(
        "Remove the access key “Laptop”?",
      );
      expect(remove).not.toHaveBeenCalled();
      fireEvent.change(within(dialog).getByLabelText("Current password"), {
        target: { value: "correct horse battery" },
      });
      fireEvent.click(
        within(dialog).getByRole("button", { name: "Remove the key" }),
      );
      await waitFor(() =>
        expect(remove).toHaveBeenCalledWith("correct horse battery", "k2"),
      );
      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
      expect(screen.queryByText("Laptop")).toBeNull();
      expect(screen.getByText("My phone")).toBeInTheDocument();
      expect(toast.success).toHaveBeenCalledWith("The access key was removed.");
    });

    it("stays open and says so when the password is wrong", async () => {
      vi.spyOn(api, "removePasskey").mockRejectedValue(
        new ApiError(403, "This is not the password.", "wrong_password"),
      );
      const dialog = await open();
      fireEvent.change(within(dialog).getByLabelText("Current password"), {
        target: { value: "wrong" },
      });
      fireEvent.click(
        within(dialog).getByRole("button", { name: "Remove the key" }),
      );
      expect(await within(dialog).findByRole("alert")).toHaveTextContent(
        "This is not the password.",
      );
      expect(screen.getByRole("dialog")).toBeInTheDocument();
      expect(
        within(screen.getByRole("list", { hidden: true })).getByText("Laptop"),
      ).toBeInTheDocument();
      expect(toast.success).not.toHaveBeenCalled();
    });

    it("asks for the password before sending anything", async () => {
      const remove = vi.spyOn(api, "removePasskey");
      const dialog = await open();
      fireEvent.click(
        within(dialog).getByRole("button", { name: "Remove the key" }),
      );
      expect(await within(dialog).findByRole("alert")).toHaveTextContent(
        "Type the password.",
      );
      expect(remove).not.toHaveBeenCalled();
    });

    it("changes nothing when cancelled", async () => {
      const remove = vi.spyOn(api, "removePasskey");
      const dialog = await open();
      fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
      expect(remove).not.toHaveBeenCalled();
      expect(screen.getByText("Laptop")).toBeInTheDocument();
    });

    describe("a refused removal", () => {
      const refuse = async (failure: unknown) => {
        vi.spyOn(api, "removePasskey").mockRejectedValue(failure);
        const dialog = await open();
        fireEvent.change(within(dialog).getByLabelText("Current password"), {
          target: { value: "pw" },
        });
        fireEvent.click(
          within(dialog).getByRole("button", { name: "Remove the key" }),
        );
        return dialog;
      };

      it.each([
        ["wrong_password", "This is not the password."],
        ["too_many_attempts", "Too many failed attempts. Wait 30 seconds."],
        ["password_missing", "The password is missing."],
      ])("puts %s on the password field", async (code, words) => {
        const dialog = await refuse(new ApiError(403, words, code));
        const alert = await within(dialog).findByRole("alert");
        const field = within(dialog).getByLabelText("Current password");
        expect(alert).toHaveTextContent(words);
        expect(alert.id).toBe("access-key-remove-password-error");
        expect(field).toHaveAttribute("aria-invalid", "true");
        expect(field).toHaveFocus();
        expect(screen.getByRole("dialog")).toBeInTheDocument();
      });

      it("closes, reads the list again and says so softly when the key is gone", async () => {
        await refuse(new ApiError(404, "No such key.", "passkey_not_found"));
        const read = vi.mocked(api.passkeys);
        await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
        expect(toast.notice).toHaveBeenCalledWith(
          "This access key is no longer registered.",
        );
        expect(toast.error).not.toHaveBeenCalled();
        await waitFor(() => expect(read).toHaveBeenCalledTimes(2));
        // Focus goes where a cancel would send it: the button is still there.
        await waitFor(() =>
          expect(
            screen.getByRole("button", {
              name: "Remove the access key “Laptop”",
            }),
          ).toHaveFocus(),
        );
      });

      it("does not take focus again at a later change of the list", async () => {
        await refuse(new ApiError(404, "No such key.", "passkey_not_found"));
        await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
        await waitFor(() =>
          expect(vi.mocked(api.passkeys)).toHaveBeenCalledTimes(2),
        );
        const button = screen.getByRole("button", {
          name: "Remove the access key “Laptop”",
        });
        await waitFor(() => expect(button).toHaveFocus());
        // Later, with focus nowhere (a phone does not put it on what is
        // tapped), a key is added: the list changes, focus is left alone.
        button.blur();
        browserCan(vi.fn().mockResolvedValue(made()));
        vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
        vi.spyOn(api, "finishPasskey").mockResolvedValue([
          phone,
          laptop,
          { ...phone, id: "k9", name: "Tablet" },
        ]);
        type("Current password", "pw");
        (document.activeElement as HTMLElement | null)?.blur();
        add();
        await screen.findByText("Tablet");
        expect(screen.getByLabelText(/Name of the key/)).not.toHaveFocus();
      });

      it("leaves focus alone when the list is read again in the background, later", async () => {
        await refuse(new ApiError(404, "No such key.", "passkey_not_found"));
        const read = vi.mocked(api.passkeys);
        await waitFor(() => expect(read).toHaveBeenCalledTimes(2));
        const button = screen.getByRole("button", {
          name: "Remove the access key “Laptop”",
        });
        await waitFor(() => expect(button).toHaveFocus());
        button.blur();
        // The owner comes back to the page: it reads the list again.
        read.mockResolvedValue(
          answer({
            keys: [phone, laptop, { ...phone, id: "k9", name: "Tablet" }],
          }),
        );
        focusManager.setFocused(false);
        focusManager.setFocused(true);
        await screen.findByText("Tablet");
        expect(screen.getByLabelText(/Name of the key/)).not.toHaveFocus();
      });

      it("hands focus to nothing when the list could not be read again", async () => {
        vi.spyOn(api, "passkeys")
          .mockResolvedValueOnce(answer({ keys: [laptop] }))
          .mockRejectedValueOnce(new ApiError(502, "Bad gateway."))
          .mockResolvedValue(answer({ keys: [] }));
        vi.spyOn(api, "removePasskey").mockRejectedValue(
          new ApiError(404, "No such key.", "passkey_not_found"),
        );
        renderIt();
        fireEvent.click(
          await screen.findByRole("button", {
            name: "Remove the access key “Laptop”",
          }),
        );
        const dialog = await screen.findByRole("dialog");
        fireEvent.change(within(dialog).getByLabelText("Current password"), {
          target: { value: "pw" },
        });
        fireEvent.click(
          within(dialog).getByRole("button", { name: "Remove the key" }),
        );
        await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
        await waitFor(() =>
          expect(vi.mocked(api.passkeys)).toHaveBeenCalledTimes(2),
        );
        (document.activeElement as HTMLElement | null)?.blur();
        // Much later, the owner comes back: this reading succeeds.
        focusManager.setFocused(false);
        focusManager.setFocused(true);
        await screen.findByText("No access key yet.");
        expect(screen.getByLabelText(/Name of the key/)).not.toHaveFocus();
        expect(screen.getByText("No access key yet.")).not.toHaveFocus();
      });

      it("does not move focus when the reading of the list that follows fails", async () => {
        let fail: (why: unknown) => void = () => {};
        vi.spyOn(api, "passkeys")
          .mockResolvedValueOnce(answer({ keys: [laptop] }))
          .mockReturnValueOnce(
            new Promise<PasskeysAnswer>((_resolve, reject) => {
              fail = reject;
            }),
          );
        vi.spyOn(api, "removePasskey").mockRejectedValue(
          new ApiError(404, "No such key.", "passkey_not_found"),
        );
        renderIt();
        fireEvent.click(
          await screen.findByRole("button", {
            name: "Remove the access key “Laptop”",
          }),
        );
        const dialog = await screen.findByRole("dialog");
        fireEvent.change(within(dialog).getByLabelText("Current password"), {
          target: { value: "pw" },
        });
        fireEvent.click(
          within(dialog).getByRole("button", { name: "Remove the key" }),
        );
        await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
        await waitFor(() =>
          expect(vi.mocked(api.passkeys)).toHaveBeenCalledTimes(2),
        );
        // Focus is on nothing when the list fails to be read: not sent
        // to the form for a list that was not read.
        (document.activeElement as HTMLElement | null)?.blur();
        await act(async () => {
          fail(new ApiError(502, "Bad gateway."));
        });
        await waitFor(() =>
          expect(screen.getByText("Laptop")).toBeInTheDocument(),
        );
        expect(document.activeElement).toBe(document.body);
      });

      it("sends focus to the add form when the key's button is gone", async () => {
        vi.spyOn(api, "passkeys")
          .mockResolvedValueOnce(answer({ keys: [laptop] }))
          .mockResolvedValue(answer({ keys: [] }));
        vi.spyOn(api, "removePasskey").mockRejectedValue(
          new ApiError(404, "No such key.", "passkey_not_found"),
        );
        renderIt();
        fireEvent.click(
          await screen.findByRole("button", {
            name: "Remove the access key “Laptop”",
          }),
        );
        const dialog = await screen.findByRole("dialog");
        fireEvent.change(within(dialog).getByLabelText("Current password"), {
          target: { value: "pw" },
        });
        fireEvent.click(
          within(dialog).getByRole("button", { name: "Remove the key" }),
        );
        await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
        await screen.findByText("No access key yet.");
        expect(toast.notice).toHaveBeenCalledWith(
          "This access key is no longer registered.",
        );
        await waitFor(() =>
          expect(
            screen.getByLabelText("Name of the key (optional)"),
          ).toHaveFocus(),
        );
      });

      it.each([
        [
          "state_not_written",
          new ApiError(500, "Could not be written.", "state_not_written"),
          "Could not be written.",
        ],
        [
          "a network failure",
          new TypeError("Failed to fetch"),
          /network|reach/i,
        ],
      ])(
        "says %s in a free alert, not on the password field",
        async (_, failure, words) => {
          const dialog = await refuse(failure);
          const alert = await within(dialog).findByRole("alert");
          const field = within(dialog).getByLabelText("Current password");
          expect(alert).toHaveTextContent(words);
          expect(alert.id).not.toBe("access-key-remove-password-error");
          expect(field).not.toHaveAttribute("aria-invalid", "true");
          expect(field.getAttribute("aria-describedby")).toBeNull();
          // Above the buttons, inside the dialog.
          const cancel = within(dialog).getByRole("button", { name: "Cancel" });
          expect(
            alert.compareDocumentPosition(cancel) &
              Node.DOCUMENT_POSITION_FOLLOWING,
          ).toBeTruthy();
          expect(screen.getByRole("dialog")).toBeInTheDocument();
          expect(toast.notice).not.toHaveBeenCalled();
        },
      );
    });
  });

  describe("when no public name is set", () => {
    it("still shows the keys and lets them be removed, with no form", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({
          possible: false,
          usable_here: false,
          public_name: null,
          address: null,
          keys: [phone],
        }),
      );
      renderIt();
      expect(await screen.findByText("My phone")).toBeInTheDocument();
      expect(
        screen.getByRole("button", {
          name: "Remove the access key “My phone”",
        }),
      ).toBeInTheDocument();
      expect(
        screen.getByText(/needs a public name for Meepearl/),
      ).toBeInTheDocument();
      expect(screen.queryByLabelText("Current password")).toBeNull();
      expect(
        screen.queryByRole("button", { name: "Add an access key" }),
      ).toBeNull();
    });

    it("says there is none, and still no form", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({
          possible: false,
          usable_here: false,
          public_name: null,
          address: null,
        }),
      );
      renderIt();
      expect(await screen.findByText("No access key yet.")).toBeVisible();
      expect(screen.queryByLabelText("Password")).toBeNull();
    });
  });

  describe("busy flags", () => {
    const deferred = <T,>() => {
      let resolve: (value: T) => void = () => {};
      let reject: (why: unknown) => void = () => {};
      const promise = new Promise<T>((res, rej) => {
        resolve = res;
        reject = rej;
      });
      return { promise, resolve, reject };
    };

    it("marks Add busy from the submit on, without disabling it, and sends once", async () => {
      const first = deferred<typeof OPTIONS>();
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      const start = vi
        .spyOn(api, "startPasskey")
        .mockReturnValue(first.promise);
      renderIt();
      await screen.findByText("No access key yet.");
      type("Current password", "pw");
      const button = screen.getByRole("button", { name: "Add an access key" });
      button.focus();
      fireEvent.submit(button.closest("form")!);
      fireEvent.submit(button.closest("form")!);
      fireEvent.click(button);
      await waitFor(() =>
        expect(button).toHaveAttribute("aria-disabled", "true"),
      );
      expect(button).not.toBeDisabled();
      expect(button).toHaveFocus();
      expect(start).toHaveBeenCalledTimes(1);
      first.reject(new ApiError(403, "no", "wrong_password"));
      await waitFor(() =>
        expect(button).not.toHaveAttribute("aria-disabled", "true"),
      );
    });

    it("sends a second remove only once", async () => {
      const pending = deferred<Passkey[]>();
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [phone] }));
      const remove = vi
        .spyOn(api, "removePasskey")
        .mockReturnValue(pending.promise);
      renderIt();
      fireEvent.click(
        await screen.findByRole("button", {
          name: "Remove the access key “My phone”",
        }),
      );
      const dialog = await screen.findByRole("dialog");
      fireEvent.change(within(dialog).getByLabelText("Current password"), {
        target: { value: "pw" },
      });
      const submit = within(dialog).getByRole("button", {
        name: "Remove the key",
      });
      fireEvent.click(submit);
      fireEvent.click(submit);
      fireEvent.submit(submit.closest("form")!);
      expect(remove).toHaveBeenCalledTimes(1);
      pending.resolve([]);
      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    });

    it("keeps the remove dialog shut to every way out while it works, and says so", async () => {
      const pending = deferred<Passkey[]>();
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [phone] }));
      vi.spyOn(api, "removePasskey").mockReturnValue(pending.promise);
      renderIt();
      fireEvent.click(
        await screen.findByRole("button", {
          name: "Remove the access key “My phone”",
        }),
      );
      const dialog = await screen.findByRole("dialog");
      fireEvent.change(within(dialog).getByLabelText("Current password"), {
        target: { value: "pw" },
      });
      const submit = within(dialog).getByRole("button", {
        name: "Remove the key",
      });
      fireEvent.click(submit);
      await waitFor(() =>
        expect(submit).toHaveAttribute("aria-disabled", "true"),
      );
      expect(dialog.querySelector('[aria-live="polite"]')).toHaveTextContent(
        "Removing…",
      );
      expect(
        within(dialog).getByRole("button", { name: "Cancel" }),
      ).toHaveAttribute("aria-disabled", "true");
      fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
      fireEvent.keyDown(dialog, { key: "Escape" });
      fireEvent.click(within(dialog).getByRole("button", { name: "Close" }));
      expect(screen.getByRole("dialog")).toBeInTheDocument();
      pending.resolve([]);
      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    });

    it("lets a key be removed while another is being added", async () => {
      const device = deferred<unknown>();
      browserCan(vi.fn().mockReturnValue(device.promise));
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [phone] }));
      vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      const remove = vi.spyOn(api, "removePasskey").mockResolvedValue([]);
      renderIt();
      await screen.findByText("My phone");
      type("Current password", "pw");
      add();
      await waitFor(() =>
        expect(
          screen.getByRole("button", { name: "Add an access key" }),
        ).toHaveAttribute("aria-disabled", "true"),
      );
      fireEvent.click(
        screen.getByRole("button", {
          name: "Remove the access key “My phone”",
        }),
      );
      const dialog = await screen.findByRole("dialog");
      fireEvent.change(within(dialog).getByLabelText("Current password"), {
        target: { value: "other" },
      });
      fireEvent.click(
        within(dialog).getByRole("button", { name: "Remove the key" }),
      );
      await waitFor(() => expect(remove).toHaveBeenCalledWith("other", "k1"));
      device.resolve(made());
    });

    it("lets a key be added while another is being removed", async () => {
      const pending = deferred<Passkey[]>();
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [phone] }));
      vi.spyOn(api, "removePasskey").mockReturnValue(pending.promise);
      const start = vi
        .spyOn(api, "startPasskey")
        .mockRejectedValue(
          new ApiError(403, "This is not the password.", "wrong_password"),
        );
      renderIt();
      fireEvent.click(
        await screen.findByRole("button", {
          name: "Remove the access key “My phone”",
        }),
      );
      const dialog = await screen.findByRole("dialog");
      fireEvent.change(within(dialog).getByLabelText("Current password"), {
        target: { value: "pw" },
      });
      fireEvent.click(
        within(dialog).getByRole("button", { name: "Remove the key" }),
      );
      // The form behind the dialog: reached by the code, as a script would.
      const form = document
        .getElementById("access-key-name")!
        .closest("form") as HTMLFormElement;
      fireEvent.change(document.getElementById("access-key-password")!, {
        target: { value: "pw2" },
      });
      fireEvent.submit(form);
      await waitFor(() =>
        expect(start).toHaveBeenCalledWith("pw2", expect.anything()),
      );
      pending.resolve([]);
    });
  });

  describe("closing the remove dialog", () => {
    const openFor = async (keys: Passkey[], name: string) => {
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys }));
      renderIt();
      await screen.findByText(name);
      fireEvent.click(
        screen.getByRole("button", { name: `Remove the access key “${name}”` }),
      );
      return screen.findByRole("dialog");
    };

    it.each([
      [
        "Cancel",
        (dialog: HTMLElement) =>
          fireEvent.click(
            within(dialog).getByRole("button", { name: "Cancel" }),
          ),
      ],
      [
        "Escape",
        (dialog: HTMLElement) => fireEvent.keyDown(dialog, { key: "Escape" }),
      ],
      [
        "the X",
        (dialog: HTMLElement) =>
          fireEvent.click(
            within(dialog).getByRole("button", { name: "Close" }),
          ),
      ],
    ])(
      "empties the password and the error when closed by %s",
      async (_, close) => {
        vi.spyOn(api, "removePasskey").mockRejectedValue(
          new ApiError(403, "This is not the password.", "wrong_password"),
        );
        const dialog = await openFor([phone, laptop], "Laptop");
        fireEvent.change(within(dialog).getByLabelText("Current password"), {
          target: { value: "wrong" },
        });
        fireEvent.click(
          within(dialog).getByRole("button", { name: "Remove the key" }),
        );
        await within(dialog).findByRole("alert");
        close(dialog);
        await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
        fireEvent.click(
          screen.getByRole("button", {
            name: "Remove the access key “Laptop”",
          }),
        );
        const again = await screen.findByRole("dialog");
        expect(within(again).getByLabelText("Current password")).toHaveValue(
          "",
        );
        expect(within(again).queryByRole("alert")).toBeNull();
      },
    );

    it("puts focus back on the Remove button that opened it, after a cancel", async () => {
      const dialog = await openFor([phone, laptop], "Laptop");
      fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
      await waitFor(() =>
        expect(
          screen.getByRole("button", {
            name: "Remove the access key “Laptop”",
          }),
        ).toHaveFocus(),
      );
    });

    const removeAndSettle = async (dialog: HTMLElement, left: Passkey[]) => {
      vi.spyOn(api, "removePasskey").mockResolvedValue(left);
      fireEvent.change(within(dialog).getByLabelText("Current password"), {
        target: { value: "pw" },
      });
      fireEvent.click(
        within(dialog).getByRole("button", { name: "Remove the key" }),
      );
      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    };
    const third: Passkey = { ...phone, id: "k3", name: "Tablet" };

    it("focuses the Remove button of the next key after a removal", async () => {
      const dialog = await openFor([phone, laptop, third], "Laptop");
      await removeAndSettle(dialog, [phone, third]);
      await waitFor(() =>
        expect(
          screen.getByRole("button", {
            name: "Remove the access key “Tablet”",
          }),
        ).toHaveFocus(),
      );
    });

    it("focuses the one before when the last was removed", async () => {
      const dialog = await openFor([phone, laptop, third], "Tablet");
      await removeAndSettle(dialog, [phone, laptop]);
      await waitFor(() =>
        expect(
          screen.getByRole("button", {
            name: "Remove the access key “Laptop”",
          }),
        ).toHaveFocus(),
      );
    });

    it("focuses the name field when none is left and a key can be added", async () => {
      const dialog = await openFor([phone], "My phone");
      await removeAndSettle(dialog, []);
      await waitFor(() =>
        expect(
          screen.getByLabelText("Name of the key (optional)"),
        ).toHaveFocus(),
      );
    });

    it("focuses the 'no key yet' sentence when there is no form either", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({ usable_here: false, keys: [phone] }),
      );
      renderIt();
      await screen.findByText("My phone");
      fireEvent.click(
        screen.getByRole("button", {
          name: "Remove the access key “My phone”",
        }),
      );
      const dialog = await screen.findByRole("dialog");
      await removeAndSettle(dialog, []);
      const none = await screen.findByText("No access key yet.");
      expect(none).toHaveAttribute("tabindex", "-1");
      await waitFor(() => expect(none).toHaveFocus());
    });
  });

  describe("while the dialog closes", () => {
    afterEach(() => {
      vi.restoreAllMocks();
    });

    it("keeps the key's name in the title until the dialog has gone", async () => {
      // The browser has an animation on the way out: the dialog stays
      // in the page for a while after it was closed.
      const real = window.getComputedStyle.bind(window);
      vi.spyOn(window, "getComputedStyle").mockImplementation(
        (element: Element, pseudo?: string | null) => {
          const style = real(element, pseudo);
          const closed = element.getAttribute("data-state") === "closed";
          return new Proxy(style, {
            get: (target, name) =>
              name === "animationName"
                ? closed
                  ? "out"
                  : "in"
                : name === "animationDuration"
                  ? "1s"
                  : Reflect.get(target, name),
          });
        },
      );
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [phone] }));
      renderIt();
      fireEvent.click(
        await screen.findByRole("button", {
          name: "Remove the access key “My phone”",
        }),
      );
      const dialog = await screen.findByRole("dialog");
      fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
      const heading = within(dialog).getByRole("heading");
      expect(dialog).toBeInTheDocument();
      expect(dialog).toHaveAttribute("data-state", "closed");
      expect(heading).toHaveTextContent("Remove the access key “My phone”?");
      expect(heading).not.toHaveTextContent("“”");
    });
  });

  describe("the live regions", () => {
    const regions = (root: ParentNode) =>
      Array.from(root.querySelectorAll('[aria-live="polite"]'));

    it("are in the page, empty, when nothing is under way", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [phone] }));
      renderIt();
      await screen.findByText("My phone");
      const [region] = regions(document.body);
      expect(region).toBeInTheDocument();
      expect(region).toBeEmptyDOMElement();
      expect(region).not.toHaveClass("hidden");
      expect(region.className).not.toMatch(/empty:hidden/);
      fireEvent.click(
        screen.getByRole("button", { name: /Remove the access/ }),
      );
      const dialog = await screen.findByRole("dialog");
      const [inside] = regions(dialog);
      expect(inside).toBeInTheDocument();
      expect(inside).toBeEmptyDOMElement();
    });

    it("take no gap of their own while empty, and one while they speak", async () => {
      browserCan(vi.fn().mockReturnValue(new Promise(() => {})));
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      renderIt();
      await screen.findByText("No access key yet.");
      const [region] = regions(document.body);
      expect(region).not.toHaveClass("mb-2");
      expect(region.parentElement).toHaveClass("flex", "flex-col");
      type("Current password", "pw");
      add();
      await waitFor(() =>
        expect(region).toHaveTextContent("Waiting for the device…"),
      );
      expect(region).toHaveClass("mb-2");
    });
  });

  describe("the limits the server says", () => {
    it("says the list is full at the number the server gives, and offers no add", async () => {
      const three = Array.from({ length: 3 }, (_, i) => ({
        ...phone,
        id: `k${i}`,
        name: `Key ${i}`,
      }));
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({ keys: three, most: 3 }),
      );
      renderIt();
      expect(
        await screen.findByText(/You have 3 access keys, the most allowed/),
      ).toBeInTheDocument();
      expect(
        screen.queryByRole("button", { name: "Add an access key" }),
      ).toBeNull();
    });

    it("the server's refusal of a long name is shown under the name field", async () => {
      // The page does not count characters: the server does, and says.
      const long = "n".repeat(13);
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ name_at_most: 12 }));
      vi.spyOn(api, "startPasskey").mockRejectedValue(
        new ApiError(
          400,
          "Give a name of at most 12 characters, on one line.",
          "passkey_name_invalid",
        ),
      );
      renderIt();
      const field = await screen.findByLabelText(/Name of the key/);
      expect(field).not.toHaveAttribute("maxlength");
      type("Name of the key (optional)", long);
      type("Current password", "pw");
      add();
      const alert = await screen.findByRole("alert");
      expect(alert).toHaveTextContent("at most 12 characters");
      expect(field.getAttribute("aria-describedby")).toContain(alert.id);
      expect(field).toHaveValue(long);
    });

    it("the server's refusal is shown under the name field when it says no length", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      vi.spyOn(api, "startPasskey").mockRejectedValue(
        new ApiError(400, "This name is not accepted.", "passkey_name_invalid"),
      );
      renderIt();
      const field = await screen.findByLabelText(/Name of the key/);
      type("Name of the key (optional)", "n".repeat(41));
      type("Current password", "pw");
      add();
      const alert = await screen.findByRole("alert");
      expect(field.getAttribute("aria-describedby")).toContain(alert.id);
      expect(field).toHaveValue("n".repeat(41));
    });

    it("sends a name of 40 characters that ends with an emoji whole", async () => {
      // 41 units for the browser, 40 characters for the server.
      const name = "n".repeat(39) + "\u{1F600}";
      browserCan(vi.fn().mockResolvedValue(made()));
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      const start = vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      vi.spyOn(api, "finishPasskey").mockResolvedValue([phone]);
      renderIt();
      const field = await screen.findByLabelText(/Name of the key/);
      expect(field).not.toHaveAttribute("maxlength");
      type("Name of the key (optional)", name);
      type("Current password", "pw");
      add();
      await waitFor(() => expect(start).toHaveBeenCalled());
      expect(start).toHaveBeenCalledWith("pw", name);
    });
  });

  describe("the tenth key", () => {
    it("does not move focus to the 'full' sentence when it is already full at the first load", async () => {
      const ten = Array.from({ length: 10 }, (_, i) => ({
        ...phone,
        id: `k${i}`,
        name: `Key ${i}`,
      }));
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: ten }));
      renderIt();
      const full = await screen.findByText(/You have 10 access keys/);
      await new Promise((resolve) => setTimeout(resolve, 20));
      expect(full).not.toHaveFocus();
      expect(document.body).toHaveFocus();
    });

    it("moves focus to the 'full' sentence when the form goes away", async () => {
      const nine = Array.from({ length: 9 }, (_, i) => ({
        ...phone,
        id: `k${i}`,
        name: `Key ${i}`,
      }));
      const ten = [...nine, { ...phone, id: "k9", name: "Key 9" }];
      browserCan(vi.fn().mockResolvedValue(made()));
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: nine }));
      vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      vi.spyOn(api, "finishPasskey").mockResolvedValue(ten);
      renderIt();
      await screen.findByText("Key 8");
      type("Current password", "pw");
      add();
      const full = await screen.findByText(/You have 10 access keys/);
      expect(full).toHaveAttribute("tabindex", "-1");
      await waitFor(() => expect(full).toHaveFocus());
    });
  });

  describe("a list that filled up elsewhere", () => {
    it("reads the list again when adding is refused as full, and follows with the full sentence", async () => {
      const keys = (n: number) =>
        Array.from({ length: n }, (_, i) => ({
          ...phone,
          id: `k${i}`,
          name: `Key ${i}`,
        }));
      browserCan(vi.fn().mockResolvedValue(made()));
      const read = vi
        .spyOn(api, "passkeys")
        .mockResolvedValueOnce(answer({ keys: keys(9) }))
        .mockResolvedValue(answer({ keys: keys(10) }));
      vi.spyOn(api, "startPasskey").mockRejectedValue(
        new ApiError(409, "Full.", "passkeys_full"),
      );
      renderIt();
      await screen.findByText("Key 8");
      expect(read).toHaveBeenCalledTimes(1);
      type("Current password", "pw");
      add();
      await waitFor(() => expect(read).toHaveBeenCalledTimes(2));
      const full = await screen.findByText(/You have 10 access keys/);
      await waitFor(() => expect(full).toHaveFocus());
      expect(
        screen.queryByRole("button", { name: "Add an access key" }),
      ).toBeNull();
    });

    it("does not bring the refusal back when a key is removed and the form returns", async () => {
      const keys = (n: number) =>
        Array.from({ length: n }, (_, i) => ({
          ...phone,
          id: `k${i}`,
          name: `Key ${i}`,
        }));
      browserCan(vi.fn().mockResolvedValue(made()));
      vi.spyOn(api, "passkeys")
        .mockResolvedValueOnce(answer({ keys: keys(9) }))
        .mockResolvedValue(answer({ keys: keys(10) }));
      vi.spyOn(api, "startPasskey").mockRejectedValue(
        new ApiError(
          409,
          "10 access keys are registered already, the most allowed. Remove one first.",
          "passkeys_full",
        ),
      );
      const remove = vi.spyOn(api, "removePasskey").mockResolvedValue(keys(9));
      renderIt();
      await screen.findByText("Key 8");
      type("Current password", "pw");
      add();
      await screen.findByText(/You have 10 access keys/);
      fireEvent.click(
        screen.getByRole("button", { name: "Remove the access key “Key 9”" }),
      );
      const dialog = await screen.findByRole("dialog");
      fireEvent.change(within(dialog).getByLabelText("Current password"), {
        target: { value: "pw" },
      });
      fireEvent.click(
        within(dialog).getByRole("button", { name: "Remove the key" }),
      );
      await waitFor(() => expect(remove).toHaveBeenCalled());
      await screen.findByRole("button", { name: "Add an access key" });
      expect(
        screen
          .queryAllByRole("alert")
          .filter((a) => /Remove one first/.test(a.textContent ?? "")),
      ).toEqual([]);
    });

    it("moves focus to the full sentence only for the reading that follows the refusal", async () => {
      const keys = (n: number) =>
        Array.from({ length: n }, (_, i) => ({
          ...phone,
          id: `k${i}`,
          name: `Key ${i}`,
        }));
      browserCan(vi.fn().mockResolvedValue(made()));
      const read = vi
        .spyOn(api, "passkeys")
        .mockResolvedValueOnce(answer({ keys: keys(9) }))
        .mockResolvedValueOnce(answer({ keys: keys(9) }))
        .mockResolvedValue(answer({ keys: keys(10) }));
      vi.spyOn(api, "startPasskey").mockRejectedValue(
        new ApiError(409, "Full.", "passkeys_full"),
      );
      const client = new QueryClient({
        defaultOptions: { queries: { retry: false } },
      });
      render(
        <QueryClientProvider client={client}>
          <AccessContext.Provider value={access}>
            <AccessKeys />
          </AccessContext.Provider>
        </QueryClientProvider>,
      );
      await screen.findByText("Key 8");
      type("Current password", "pw");
      add();
      await waitFor(() => expect(read).toHaveBeenCalledTimes(2));
      await screen.findByRole("alert");
      // Not full after all: the user stays where they are.
      const field = screen.getByLabelText("Current password");
      field.focus();
      await act(async () => {
        await client.invalidateQueries({ queryKey: ["passkeys"] });
      });
      const full = await screen.findByText(/You have 10 access keys/);
      expect(full).not.toHaveFocus();
    });

    it("does not bring back a refusal that came once the list was already full", async () => {
      const keys = (n: number) =>
        Array.from({ length: n }, (_, i) => ({
          ...phone,
          id: `k${i}`,
          name: `Key ${i}`,
        }));
      const client = new QueryClient({
        defaultOptions: { queries: { retry: false } },
      });
      // The list fills up elsewhere while the device makes the key.
      browserCan(
        vi.fn().mockImplementation(async () => {
          await client.invalidateQueries({ queryKey: ["passkeys"] });
          return made();
        }),
      );
      vi.spyOn(api, "passkeys")
        .mockResolvedValueOnce(answer({ keys: keys(9) }))
        .mockResolvedValue(answer({ keys: keys(10) }));
      vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      const finish = vi
        .spyOn(api, "finishPasskey")
        .mockRejectedValue(
          new ApiError(
            409,
            "10 access keys are registered already, the most allowed. Remove one first.",
            "passkeys_full",
          ),
        );
      const remove = vi.spyOn(api, "removePasskey").mockResolvedValue(keys(9));
      render(
        <QueryClientProvider client={client}>
          <AccessContext.Provider value={access}>
            <AccessKeys />
          </AccessContext.Provider>
        </QueryClientProvider>,
      );
      await screen.findByText("Key 8");
      type("Current password", "pw");
      add();
      await waitFor(() => expect(finish).toHaveBeenCalled());
      await screen.findByText(/You have 10 access keys/);
      fireEvent.click(
        screen.getByRole("button", { name: "Remove the access key “Key 9”" }),
      );
      const dialog = await screen.findByRole("dialog");
      fireEvent.change(within(dialog).getByLabelText("Current password"), {
        target: { value: "pw" },
      });
      fireEvent.click(
        within(dialog).getByRole("button", { name: "Remove the key" }),
      );
      await waitFor(() => expect(remove).toHaveBeenCalled());
      await screen.findByRole("button", { name: "Add an access key" });
      expect(
        screen
          .queryAllByRole("alert")
          .filter((a) => /Remove one first/.test(a.textContent ?? "")),
      ).toEqual([]);
    });
  });

  describe("errors of the add form", () => {
    const ready = async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      renderIt();
      await screen.findByText("No access key yet.");
    };

    it("puts a missing password on its field and focuses it", async () => {
      await ready();
      add();
      const field = screen.getByLabelText("Current password");
      const alert = await screen.findByRole("alert");
      expect(alert).toHaveTextContent("Type the password.");
      expect(field).toHaveAttribute("aria-invalid", "true");
      expect(field.getAttribute("aria-describedby")).toContain(alert.id);
      expect(field).toHaveFocus();
    });

    it.each([
      ["wrong_password", "This is not the password."],
      ["too_many_attempts", "Too many failed attempts. Wait 30 seconds."],
    ])("puts %s on the password field", async (code, words) => {
      await ready();
      vi.spyOn(api, "startPasskey").mockRejectedValue(
        new ApiError(403, words, code),
      );
      type("Current password", "pw");
      add();
      const alert = await screen.findByRole("alert");
      const field = screen.getByLabelText("Current password");
      expect(alert.id).toBe("access-key-password-error");
      expect(field).toHaveAttribute("aria-invalid", "true");
      expect(field).toHaveFocus();
    });

    it("puts a refused name under the name field, marks it and focuses it", async () => {
      await ready();
      vi.spyOn(api, "startPasskey").mockRejectedValue(
        new ApiError(400, "This name is not accepted.", "passkey_name_invalid"),
      );
      type("Name of the key (optional)", "bad");
      type("Current password", "pw");
      add();
      const alert = await screen.findByRole("alert");
      const name = screen.getByLabelText("Name of the key (optional)");
      expect(alert.id).toBeTruthy();
      expect(name).toHaveAttribute("aria-invalid", "true");
      expect(name.getAttribute("aria-describedby")).toContain(alert.id);
      expect(name).toHaveFocus();
      expect(screen.getByLabelText("Current password")).not.toHaveAttribute(
        "aria-invalid",
        "true",
      );
    });

    it("clears the error when the password is typed again", async () => {
      await ready();
      add();
      await screen.findByRole("alert");
      type("Current password", "p");
      expect(screen.queryByRole("alert")).toBeNull();
    });

    it("clears the name error when the name is typed again", async () => {
      await ready();
      vi.spyOn(api, "startPasskey").mockRejectedValue(
        new ApiError(400, "This name is not accepted.", "passkey_name_invalid"),
      );
      type("Name of the key (optional)", "bad");
      type("Current password", "pw");
      add();
      await screen.findByRole("alert");
      type("Name of the key (optional)", "better");
      expect(screen.queryByRole("alert")).toBeNull();
      expect(
        screen.getByLabelText("Name of the key (optional)"),
      ).not.toHaveAttribute("aria-invalid", "true");
    });

    it("keeps the free alert for the device's refusals", async () => {
      browserCan(
        vi.fn().mockRejectedValue(new DOMException("x", "NotAllowedError")),
      );
      await ready();
      vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      type("Current password", "pw");
      add();
      const alert = await screen.findByRole("alert");
      expect(alert.id).not.toBe("access-key-password-error");
      expect(screen.getByLabelText("Current password")).not.toHaveAttribute(
        "aria-invalid",
        "true",
      );
    });

    it.each([
      ["a login_required", 401, "login_required"],
      ["a password_not_set", 401, "password_not_set"],
    ])("shows no duplicate alert for %s on add", async (_, status, code) => {
      await ready();
      vi.spyOn(api, "startPasskey").mockRejectedValue(
        new ApiError(status, "Sign in first.", code),
      );
      type("Current password", "pw");
      add();
      await waitFor(() =>
        expect(
          screen.getByRole("button", { name: "Add an access key" }),
        ).not.toHaveAttribute("aria-disabled", "true"),
      );
      expect(screen.queryByRole("alert")).toBeNull();
    });

    it("shows no duplicate alert for a login_required on remove", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [phone] }));
      const remove = vi
        .spyOn(api, "removePasskey")
        .mockRejectedValue(
          new ApiError(401, "Sign in first.", "login_required"),
        );
      renderIt();
      fireEvent.click(
        await screen.findByRole("button", {
          name: "Remove the access key “My phone”",
        }),
      );
      const dialog = await screen.findByRole("dialog");
      fireEvent.change(within(dialog).getByLabelText("Current password"), {
        target: { value: "pw" },
      });
      fireEvent.click(
        within(dialog).getByRole("button", { name: "Remove the key" }),
      );
      await waitFor(() => expect(remove).toHaveBeenCalled());
      await waitFor(() =>
        expect(
          within(dialog).getByRole("button", { name: "Remove the key" }),
        ).not.toHaveAttribute("aria-disabled", "true"),
      );
      expect(within(dialog).queryByRole("alert")).toBeNull();
    });

    it("empties the name after a success", async () => {
      browserCan(vi.fn().mockResolvedValue(made()));
      await ready();
      vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      vi.spyOn(api, "finishPasskey").mockResolvedValue([phone]);
      type("Name of the key (optional)", "Mine");
      type("Current password", "pw");
      add();
      await screen.findByText("My phone");
      expect(screen.getByLabelText("Name of the key (optional)")).toHaveValue(
        "",
      );
    });

    it("sends the add request once on a double submit", async () => {
      await ready();
      const start = vi
        .spyOn(api, "startPasskey")
        .mockReturnValue(new Promise(() => {}));
      type("Current password", "pw");
      const form = screen
        .getByRole("button", { name: "Add an access key" })
        .closest("form")!;
      fireEvent.submit(form);
      fireEvent.submit(form);
      expect(start).toHaveBeenCalledTimes(1);
    });
  });

  describe("what the browser throws", () => {
    const tryIt = async (create: unknown) => {
      browserCan(create);
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      const finish = vi.spyOn(api, "finishPasskey");
      renderIt();
      await screen.findByText("No access key yet.");
      type("Current password", "pw");
      add();
      const alert = await screen.findByRole("alert");
      expect(finish).not.toHaveBeenCalled();
      return alert;
    };

    it("says the generic text for a TypeError", async () => {
      const alert = await tryIt(vi.fn().mockRejectedValue(new TypeError("x")));
      expect(alert).toHaveTextContent("The device could not make the key.");
      expect(alert).not.toHaveTextContent("cannot be reached");
    });

    it("says the generic text for anything that is not a DOMException", async () => {
      const alert = await tryIt(vi.fn().mockRejectedValue("odd"));
      expect(alert).toHaveTextContent("The device could not make the key.");
    });

    it("gives the device a signal, and aborts it when the page goes", async () => {
      const create = vi.fn().mockReturnValue(new Promise(() => {}));
      browserCan(create);
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      const { unmount } = renderIt();
      await screen.findByText("No access key yet.");
      type("Current password", "pw");
      add();
      await waitFor(() => expect(create).toHaveBeenCalledTimes(1));
      const { signal } = create.mock.calls[0][0];
      expect(signal).toBeInstanceOf(AbortSignal);
      expect(signal.aborted).toBe(false);
      unmount();
      expect(signal.aborted).toBe(true);
    });

    it("sends and shows nothing when the device then says it was aborted", async () => {
      let fail: (reason: unknown) => void = () => {};
      const create = vi.fn().mockReturnValue(
        new Promise((_resolve, reject) => {
          fail = reject;
        }),
      );
      browserCan(create);
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      const finish = vi.spyOn(api, "finishPasskey");
      const errors = vi.spyOn(console, "error").mockImplementation(() => {});
      const { unmount, container } = renderIt();
      await screen.findByText("No access key yet.");
      type("Current password", "pw");
      add();
      await waitFor(() => expect(create).toHaveBeenCalledTimes(1));
      unmount();
      fail(new DOMException("", "AbortError"));
      await new Promise((r) => setTimeout(r, 20));
      expect(finish).not.toHaveBeenCalled();
      expect(errors).not.toHaveBeenCalled();
      expect(container).toBeEmptyDOMElement();
    });

    it("does not blame the device when Meepearl's options cannot be used", async () => {
      const create = vi.fn();
      browserCan(create);
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      vi.spyOn(api, "startPasskey").mockResolvedValue({
        ...OPTIONS,
        challenge: "!!!not base64!!!",
      });
      renderIt();
      await screen.findByText("No access key yet.");
      type("Current password", "pw");
      add();
      const alert = await screen.findByRole("alert");
      expect(create).not.toHaveBeenCalled();
      expect(alert).toHaveTextContent("Reload the page and try again.");
      expect(alert).not.toHaveTextContent("The device could not");
    });

    it("says the generic text for a null credential", async () => {
      const alert = await tryIt(vi.fn().mockResolvedValue(null));
      expect(alert).toHaveTextContent("The device could not make the key.");
    });
  });

  describe("loading and failure", () => {
    it("announces the loading as a status", async () => {
      vi.spyOn(api, "passkeys").mockReturnValue(new Promise(() => {}));
      renderIt();
      expect(await screen.findByRole("status")).toHaveTextContent(
        "Reading the access keys…",
      );
    });

    it("alerts and offers to try again when there is no data", async () => {
      const read = vi
        .spyOn(api, "passkeys")
        .mockRejectedValueOnce(new ApiError(500, "x"))
        .mockResolvedValue(answer({ keys: [phone] }));
      renderIt();
      const alert = await screen.findByRole("alert");
      expect(alert).toHaveTextContent("The access keys could not be read.");
      fireEvent.click(screen.getByRole("button", { name: "Try again" }));
      expect(await screen.findByText("My phone")).toBeInTheDocument();
      expect(read).toHaveBeenCalledTimes(2);
    });

    it("keeps the list when a refresh fails", async () => {
      const client = new QueryClient({
        defaultOptions: { queries: { retry: false } },
      });
      vi.spyOn(api, "passkeys")
        .mockResolvedValueOnce(answer({ keys: [phone] }))
        .mockRejectedValue(new ApiError(500, "x"));
      render(
        <QueryClientProvider client={client}>
          <AccessContext.Provider value={access}>
            <AccessKeys />
          </AccessContext.Provider>
        </QueryClientProvider>,
      );
      await screen.findByText("My phone");
      await client.refetchQueries({ queryKey: ["passkeys"] });
      await waitFor(() =>
        expect(client.getQueryState(["passkeys"])?.status).toBe("error"),
      );
      expect(screen.getByText("My phone")).toBeInTheDocument();
      expect(screen.queryByRole("alert")).toBeNull();
    });
  });

  describe("the address", () => {
    afterEach(() => {
      Reflect.deleteProperty(window, "isSecureContext");
    });

    it("says the page must be opened over https on plain HTTP", async () => {
      browserCan(undefined);
      Object.defineProperty(window, "isSecureContext", {
        value: false,
        configurable: true,
      });
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [phone] }));
      renderIt();
      expect(
        await screen.findByText(
          /Browsers make access keys only on a page opened over HTTPS/,
        ),
      ).toBeInTheDocument();
      expect(screen.queryByText(/This browser cannot make/)).toBeNull();
    });

    it("links to the settings at the public name", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({ usable_here: false }),
      );
      renderIt();
      const link = await screen.findByRole("link", {
        name: "https://meepearl.example",
      });
      expect(link).toHaveAttribute(
        "href",
        "https://meepearl.example/settings/access",
      );
    });

    it("keeps the port of the address, in the link and in its text", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({
          usable_here: false,
          public_name: "printer.example.org",
          address: "https://printer.example.org:8443",
        }),
      );
      renderIt();
      const link = await screen.findByRole("link", {
        name: "https://printer.example.org:8443",
      });
      expect(link).toHaveAttribute(
        "href",
        "https://printer.example.org:8443/settings/access",
      );
    });

    it("builds the link from the address, not from the public name", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({
          usable_here: false,
          public_name: "other.example",
          address: "https://printer.example.org:8443",
        }),
      );
      renderIt();
      expect(await screen.findByRole("link")).toHaveAttribute(
        "href",
        "https://printer.example.org:8443/settings/access",
      );
    });

    it("says the sentence without a link when the address is not known", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({
          usable_here: false,
          public_name: "meepearl.example",
          address: null,
        }),
      );
      renderIt();
      await screen.findByText(/public name, over HTTPS/);
      expect(screen.queryByRole("link")).toBeNull();
    });

    it("says the sentence without a link when there is no name", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({ usable_here: false, address: null }),
      );
      renderIt();
      await screen.findByText(/public name, over HTTPS/);
      expect(screen.queryByRole("link")).toBeNull();
    });
  });

  describe("the look of the page", () => {
    it("keeps the words of a button on one line", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [phone] }));
      renderIt();
      await screen.findByText("My phone");
      expect(
        screen.getByRole("button", { name: "Add an access key" }),
      ).toHaveClass("whitespace-nowrap");
      const remove = screen.getByRole("button", {
        name: "Remove the access key “My phone”",
      });
      expect(remove).toHaveClass("whitespace-nowrap");
      fireEvent.click(remove);
      const dialog = await screen.findByRole("dialog");
      expect(
        within(dialog).getByRole("button", { name: "Remove the key" }),
      ).toHaveClass("whitespace-nowrap");
    });

    it("isolates a name from the text around it", async () => {
      const hebrew: Passkey = { ...phone, name: "הטלפון שלי" };
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [hebrew] }));
      renderIt();
      const item = within(await screen.findByRole("list")).getByRole(
        "listitem",
      );
      expect(item.querySelector("bdi")).toHaveTextContent("הטלפון שלי");
      fireEvent.click(within(item).getByRole("button"));
      const dialog = await screen.findByRole("dialog");
      expect(dialog.querySelector("h2 bdi")).toHaveTextContent("הטלפון שלי");
    });

    it("lets long addresses and names wrap", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({ usable_here: false, keys: [phone] }),
      );
      renderIt();
      const link = await screen.findByRole("link");
      expect(link).toHaveClass("[overflow-wrap:anywhere]");
      expect(link.closest("p")).toHaveClass("[overflow-wrap:anywhere]");
      fireEvent.click(
        screen.getByRole("button", { name: /Remove the access/ }),
      );
      const dialog = await screen.findByRole("dialog");
      expect(dialog.querySelector("h2 bdi")).toHaveClass(
        "[overflow-wrap:anywhere]",
      );
    });

    it("shows the last-used date, not the creation date", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [phone] }));
      renderIt();
      const item = await screen.findByRole("listitem");
      const [created, used] = Array.from(item.querySelectorAll("time"));
      expect(created).toHaveAttribute(
        "datetime",
        new Date(CREATED * 1000).toISOString(),
      );
      expect(used).toHaveAttribute(
        "datetime",
        new Date(USED * 1000).toISOString(),
      );
      expect(item).toHaveTextContent(/Last used .*Dec.*2026/);
    });

    it("says a date that is a string without a date, and does not throw", async () => {
      const odd = {
        id: "z",
        name: "Odd",
        created: "yesterday",
        last_used: "never",
      } as unknown as Passkey;
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [odd] }));
      renderIt();
      const item = await screen.findByRole("listitem");
      expect(item).toHaveTextContent("Odd");
      expect(item).toHaveTextContent("Added");
      expect(item).toHaveTextContent("Last used");
      expect(item.textContent).not.toMatch(/\d|yesterday|never/);
      expect(item.querySelectorAll("time")).toHaveLength(0);
    });

    it("does not break on dates that are not dates", async () => {
      const odd = {
        id: "z",
        name: "Odd",
        created: Number.NaN,
        last_used: 1e20,
      } as Passkey;
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [odd] }));
      renderIt();
      const item = await screen.findByRole("listitem");
      expect(item).toHaveTextContent("Odd");
      expect(item).toHaveTextContent("Added");
      expect(item.querySelectorAll("time")).toHaveLength(0);
    });
  });

  describe("the setting for the Internet", () => {
    const deferred = <T,>() => {
      let resolve: (value: T) => void = () => {};
      let reject: (why: unknown) => void = () => {};
      const promise = new Promise<T>((res, rej) => {
        resolve = res;
        reject = rej;
      });
      return { promise, resolve, reject };
    };
    const SWITCH = "Only access keys from the Internet";
    const theSwitch = () => screen.getByRole("checkbox", { name: SWITCH });
    const open = async (more: Partial<PasskeysAnswer> = {}) => {
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({ keys: [phone], ...more }),
      );
      renderIt();
      const one = await screen.findByRole("checkbox", { name: SWITCH });
      fireEvent.click(one);
      return screen.findByRole("dialog");
    };
    const confirm = (dialog: HTMLElement, name: RegExp | string) =>
      fireEvent.click(within(dialog).getByRole("button", { name }));
    const typeIn = (dialog: HTMLElement, value: string) =>
      fireEvent.change(within(dialog).getByLabelText("Current password"), {
        target: { value },
      });
    const WORKS = "On the local network the password always works.";

    it("shows what the answer says, with its help", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [phone] }));
      renderIt();
      const one = await screen.findByRole("checkbox", { name: SWITCH });
      expect(one).not.toBeChecked();
      // The same control as the other settings: a native checkbox with a
      // label that can be tapped.
      expect(one.tagName).toBe("INPUT");
      expect(one).toHaveAttribute("type", "checkbox");
      expect(one).not.toHaveAttribute("role");
      expect(one.className).toContain("h-5 w-5");
      expect(screen.getByText(SWITCH)).toHaveAttribute("for", one.id);
      const help = document.getElementById(
        one.getAttribute("aria-describedby")!.split(" ")[0],
      );
      expect(help).toHaveTextContent(
        "When this is on, the password and the one-time code are refused from the Internet. " +
          WORKS,
      );
    });

    it("shows it turned on", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({ keys: [phone], only_from_internet: true }),
      );
      renderIt();
      expect(
        await screen.findByRole("checkbox", { name: SWITCH }),
      ).toBeChecked();
    });

    it("is not there when keys cannot be used at all", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({ possible: false, usable_here: false, public_name: null }),
      );
      renderIt();
      await screen.findByText(/needs a public name for Meepearl/);
      expect(screen.queryByRole("checkbox")).toBeNull();
      expect(screen.queryByText(SWITCH)).toBeNull();
    });

    it("is there, to be turned off, where it is on and keys can no longer be made", async () => {
      // The public name was taken out of the configuration: the setting
      // is still in force.
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({
          possible: false,
          usable_here: false,
          public_name: null,
          keys: [phone],
          only_from_internet: true,
        }),
      );
      renderIt();
      const one = await screen.findByRole("checkbox", { name: SWITCH });
      expect(one).toBeChecked();
      fireEvent.click(one);
      expect(await screen.findByRole("dialog")).toBeInTheDocument();
    });

    describe("when it is turned off where keys can no longer be made", () => {
      const gone = {
        possible: false,
        usable_here: false,
        public_name: null,
        only_from_internet: true,
      };
      const turnOff = async (more: Partial<PasskeysAnswer>) => {
        const dialog = await open({ ...gone, ...more });
        vi.spyOn(api, "setKeysOnly").mockResolvedValue(
          answer({ ...gone, ...more, only_from_internet: false }),
        );
        typeIn(dialog, "pw");
        confirm(dialog, "Accept the password again");
        await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
        expect(screen.queryByRole("checkbox")).toBeNull();
      };

      it("puts focus on the first Remove button when a key is kept", async () => {
        await turnOff({ keys: [phone, laptop] });
        const first = screen.getAllByRole("button", { name: /^Remove / })[0];
        await waitFor(() => expect(document.activeElement).toBe(first));
      });

      it("puts focus on the sentence that says no key is kept", async () => {
        await turnOff({ keys: [] });
        const none = screen.getByText("No access key yet.");
        await waitFor(() => expect(document.activeElement).toBe(none));
      });
    });

    it("opens the dialog from its label, and does not change by itself", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [phone] }));
      renderIt();
      const one = await screen.findByRole("checkbox", { name: SWITCH });
      fireEvent.click(screen.getByText(SWITCH));
      expect(await screen.findByRole("dialog")).toBeInTheDocument();
      // What the server says, not what was pressed.
      expect(one).not.toBeChecked();
    });

    it("is there where keys can be seen but not made", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({ usable_here: false, keys: [phone] }),
      );
      renderIt();
      expect(
        await screen.findByRole("checkbox", { name: SWITCH }),
      ).toBeInTheDocument();
    });

    it("says that a key is needed first, where none is kept and it is off, and opens nothing", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(answer({ keys: [] }));
      renderIt();
      const one = await screen.findByRole("checkbox", { name: SWITCH });
      expect(one).toHaveAttribute("aria-disabled", "true");
      expect(one).not.toBeDisabled();
      expect(screen.getByText("Add an access key first.")).toBeInTheDocument();
      expect(
        document.getElementById(
          one.getAttribute("aria-describedby")!.split(" ").pop()!,
        ),
      ).toHaveTextContent("Add an access key first.");
      fireEvent.click(one);
      expect(screen.queryByRole("dialog")).toBeNull();
    });

    it("can still be turned off where no key is kept", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({ keys: [], only_from_internet: true }),
      );
      renderIt();
      const one = await screen.findByRole("checkbox", { name: SWITCH });
      expect(one).not.toHaveAttribute("aria-disabled");
      expect(screen.queryByText("Add an access key first.")).toBeNull();
      fireEvent.click(one);
      expect(await screen.findByRole("dialog")).toBeInTheDocument();
    });

    it("does not guess whether this page signed in with a key", async () => {
      // Said by Meepearl, when it is asked.
      const set = vi
        .spyOn(api, "setKeysOnly")
        .mockRejectedValue(
          new ApiError(
            409,
            "Sign in with an access key first.",
            "passkey_session_needed",
          ),
        );
      const dialog = await open();
      typeIn(dialog, "pw");
      confirm(dialog, "Accept only access keys");
      await waitFor(() => expect(set).toHaveBeenCalled());
    });

    it("asks to confirm turning it on, and says what it does", async () => {
      const dialog = await open();
      expect(
        within(dialog).getByRole("heading", {
          name: "Accept only access keys from the Internet?",
        }),
      ).toBeInTheDocument();
      expect(dialog).toHaveTextContent(
        "From the Internet, the password and the one-time code will be refused: only access keys will be accepted.",
      );
      expect(dialog).toHaveTextContent(
        WORKS.replace("always works", "still works"),
      );
      // What happens to the browsers signed in with the password and the code.
      expect(dialog).toHaveTextContent(
        "Every browser that signed in from the Internet with the password and the one-time code is signed out there for good (on the local network it stays signed in). Turning this off later lets them sign in again, but brings no session back.",
      );
      expect(
        within(dialog).getByRole("button", { name: "Accept only access keys" }),
      ).toBeInTheDocument();
      expect(
        within(dialog).getByRole("button", { name: "Cancel" }),
      ).toBeInTheDocument();
    });

    it("asks to confirm turning it off, and says what it does", async () => {
      const dialog = await open({ only_from_internet: true });
      expect(
        within(dialog).getByRole("heading", {
          name: "Accept the password from the Internet again?",
        }),
      ).toBeInTheDocument();
      expect(dialog).toHaveTextContent(
        "the password (with the one-time code, if one is set up) will be accepted again, as well as access keys.",
      );
      expect(dialog).toHaveTextContent(
        "Browsers signed out when this was turned on stay signed out: they will have to sign in again.",
      );
      expect(
        within(dialog).getByRole("button", {
          name: "Accept the password again",
        }),
      ).toBeInTheDocument();
    });

    it("sends the password with what is wanted, and nothing before", async () => {
      const set = vi
        .spyOn(api, "setKeysOnly")
        .mockResolvedValue(answer({ keys: [phone], only_from_internet: true }));
      const dialog = await open();
      expect(set).not.toHaveBeenCalled();
      typeIn(dialog, "correct horse");
      confirm(dialog, "Accept only access keys");
      await waitFor(() => expect(set).toHaveBeenCalledTimes(1));
      expect(set).toHaveBeenCalledWith("correct horse", true);
    });

    it("sends off when it is on", async () => {
      const set = vi
        .spyOn(api, "setKeysOnly")
        .mockResolvedValue(
          answer({ keys: [phone], only_from_internet: false }),
        );
      const dialog = await open({ only_from_internet: true });
      typeIn(dialog, "pw");
      confirm(dialog, "Accept the password again");
      await waitFor(() => expect(set).toHaveBeenCalledWith("pw", false));
    });

    it("asks for the password before sending anything", async () => {
      const set = vi.spyOn(api, "setKeysOnly");
      const dialog = await open();
      confirm(dialog, "Accept only access keys");
      const field = within(dialog).getByLabelText("Current password");
      expect(await within(dialog).findByRole("alert")).toHaveTextContent(
        "Type the password.",
      );
      expect(field).toHaveAttribute("aria-invalid", "true");
      expect(document.activeElement).toBe(field);
      expect(set).not.toHaveBeenCalled();
    });

    it("replaces the list from the answer, says so, asks the access again, and closes", async () => {
      vi.spyOn(api, "setKeysOnly").mockResolvedValue(
        answer({ keys: [phone, laptop], only_from_internet: true }),
      );
      const dialog = await open();
      typeIn(dialog, "pw");
      confirm(dialog, "Accept only access keys");
      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
      expect(theSwitch()).toBeChecked();
      // The list is the answer's, not asked again.
      expect(screen.getByText("Laptop")).toBeInTheDocument();
      expect(toast.success).toHaveBeenCalledWith(
        "From the Internet, only access keys are now accepted.",
      );
      expect(retry).toHaveBeenCalledTimes(1);
      expect(api.passkeys).toHaveBeenCalledTimes(1);
    });

    it("says so, when it is turned off", async () => {
      vi.spyOn(api, "setKeysOnly").mockResolvedValue(
        answer({ keys: [phone], only_from_internet: false }),
      );
      const dialog = await open({ only_from_internet: true });
      typeIn(dialog, "pw");
      confirm(dialog, "Accept the password again");
      await waitFor(() =>
        expect(toast.success).toHaveBeenCalledWith(
          "From the Internet, the password is accepted again.",
        ),
      );
      expect(theSwitch()).not.toBeChecked();
    });

    it("gives focus back to the switch once done", async () => {
      vi.spyOn(api, "setKeysOnly").mockResolvedValue(
        answer({ keys: [phone], only_from_internet: true }),
      );
      const dialog = await open();
      typeIn(dialog, "pw");
      confirm(dialog, "Accept only access keys");
      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
      await waitFor(() => expect(document.activeElement).toBe(theSwitch()));
    });

    describe("when it is refused", () => {
      it.each([
        ["wrong_password", 401, "The password is wrong."],
        ["too_many_attempts", 429, "Too many attempts. Wait 5 seconds."],
        ["password_missing", 400, "No password was given."],
      ])("puts %s on the password field", async (code, status, words) => {
        vi.spyOn(api, "setKeysOnly").mockRejectedValue(
          new ApiError(status, words, code),
        );
        const dialog = await open();
        typeIn(dialog, "pw");
        confirm(dialog, "Accept only access keys");
        const alert = await within(dialog).findByRole("alert");
        expect(alert).toHaveTextContent(words);
        const field = within(dialog).getByLabelText("Current password");
        expect(field).toHaveAttribute("aria-invalid", "true");
        expect(field.getAttribute("aria-describedby")).toContain(alert.id);
        expect(document.activeElement).toBe(field);
        expect(dialog).toBeInTheDocument();
        expect(toast.success).not.toHaveBeenCalled();
        expect(retry).not.toHaveBeenCalled();
      });

      it.each([
        ["passkeys_none", 409, "Add an access key first."],
        ["passkey_session_needed", 409, "Sign in with an access key first."],
        ["passkeys_unavailable", 409, "Access keys need a public name."],
        ["state_not_written", 500, "Meepearl could not save it."],
        ["something_new", 500, "Something Meepearl says."],
      ])(
        "puts %s in an alert of the dialog, not on the field",
        async (code, status, words) => {
          vi.spyOn(api, "setKeysOnly").mockRejectedValue(
            new ApiError(status, words, code),
          );
          const dialog = await open();
          typeIn(dialog, "pw");
          confirm(dialog, "Accept only access keys");
          const alert = await within(dialog).findByRole("alert");
          expect(alert).toHaveTextContent(words);
          expect(
            within(dialog).getByLabelText("Current password"),
          ).not.toHaveAttribute("aria-invalid", "true");
          expect(toast.success).not.toHaveBeenCalled();
          expect(retry).not.toHaveBeenCalled();
        },
      );

      it("says nothing of what the page says itself", async () => {
        const set = vi
          .spyOn(api, "setKeysOnly")
          .mockRejectedValue(
            new ApiError(401, "Sign in first.", "login_required"),
          );
        const dialog = await open();
        typeIn(dialog, "pw");
        confirm(dialog, "Accept only access keys");
        await waitFor(() => expect(set).toHaveBeenCalled());
        await waitFor(() =>
          expect(
            within(dialog).getByRole("button", {
              name: "Accept only access keys",
            }),
          ).not.toHaveAttribute("aria-disabled", "true"),
        );
        expect(within(dialog).queryByRole("alert")).toBeNull();
      });

      it("clears the error when the password is typed again", async () => {
        vi.spyOn(api, "setKeysOnly").mockRejectedValue(
          new ApiError(409, "Add an access key first.", "passkeys_none"),
        );
        const dialog = await open();
        typeIn(dialog, "pw");
        confirm(dialog, "Accept only access keys");
        await within(dialog).findByRole("alert");
        typeIn(dialog, "pw2");
        expect(within(dialog).queryByRole("alert")).toBeNull();
      });
    });

    describe("closing the dialog", () => {
      it.each([
        [
          "Cancel",
          (dialog: HTMLElement) =>
            fireEvent.click(
              within(dialog).getByRole("button", { name: "Cancel" }),
            ),
        ],
        [
          "Escape",
          (dialog: HTMLElement) => fireEvent.keyDown(dialog, { key: "Escape" }),
        ],
        [
          "the X",
          (dialog: HTMLElement) =>
            fireEvent.click(
              within(dialog).getByRole("button", { name: "Close" }),
            ),
        ],
      ])(
        "empties the password and the error, and gives focus back to the switch, when closed by %s",
        async (_, close) => {
          vi.spyOn(api, "setKeysOnly").mockRejectedValue(
            new ApiError(409, "Add an access key first.", "passkeys_none"),
          );
          const dialog = await open();
          typeIn(dialog, "typed password");
          confirm(dialog, "Accept only access keys");
          await within(dialog).findByRole("alert");
          close(dialog);
          await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
          await waitFor(() => expect(document.activeElement).toBe(theSwitch()));
          fireEvent.click(theSwitch());
          const again = await screen.findByRole("dialog");
          expect(within(again).getByLabelText("Current password")).toHaveValue(
            "",
          );
          expect(within(again).queryByRole("alert")).toBeNull();
          expect(
            within(again).getByLabelText("Current password"),
          ).not.toHaveAttribute("aria-invalid", "true");
        },
      );
    });

    describe("while it is saved", () => {
      it("is busy, says so, shuts every way out, and sends once", async () => {
        const pending = deferred<PasskeysAnswer>();
        const set = vi
          .spyOn(api, "setKeysOnly")
          .mockReturnValue(pending.promise);
        const dialog = await open();
        typeIn(dialog, "pw");
        const submit = within(dialog).getByRole("button", {
          name: "Accept only access keys",
        });
        // The live region is there, empty, before.
        const region = dialog.querySelector('[aria-live="polite"]')!;
        expect(region).toHaveTextContent("");
        fireEvent.click(submit);
        fireEvent.click(submit);
        await waitFor(() =>
          expect(submit).toHaveAttribute("aria-disabled", "true"),
        );
        expect(region).toHaveTextContent("Saving…");
        expect(set).toHaveBeenCalledTimes(1);
        const cancel = within(dialog).getByRole("button", { name: "Cancel" });
        expect(cancel).toHaveAttribute("aria-disabled", "true");
        fireEvent.click(cancel);
        fireEvent.keyDown(dialog, { key: "Escape" });
        fireEvent.click(within(dialog).getByRole("button", { name: "Close" }));
        expect(screen.getByRole("dialog")).toBeInTheDocument();
        pending.resolve(answer({ keys: [phone], only_from_internet: true }));
        await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
        expect(set).toHaveBeenCalledTimes(1);
      });
    });
  });

  describe("removing the last key while only keys are taken", () => {
    it("puts what Meepearl says in the free alert of the dialog, not on the password", async () => {
      vi.spyOn(api, "passkeys").mockResolvedValue(
        answer({ keys: [phone], only_from_internet: true }),
      );
      vi.spyOn(api, "removePasskey").mockRejectedValue(
        new ApiError(
          409,
          "This is the last access key, and only access keys can sign in from the Internet. Turn that off first, or add another key.",
          "passkeys_only_last_key",
        ),
      );
      renderIt();
      fireEvent.click(
        await screen.findByRole("button", {
          name: "Remove the access key “My phone”",
        }),
      );
      const dialog = await screen.findByRole("dialog");
      fireEvent.change(within(dialog).getByLabelText("Current password"), {
        target: { value: "pw" },
      });
      fireEvent.click(
        within(dialog).getByRole("button", { name: "Remove the key" }),
      );
      const alert = await within(dialog).findByRole("alert");
      expect(alert).toHaveTextContent("This is the last access key");
      expect(
        within(dialog).getByLabelText("Current password"),
      ).not.toHaveAttribute("aria-invalid", "true");
      // Still kept, and still there.
      expect(screen.getByRole("dialog")).toBeInTheDocument();
      expect(toast.success).not.toHaveBeenCalled();
    });
  });
});
