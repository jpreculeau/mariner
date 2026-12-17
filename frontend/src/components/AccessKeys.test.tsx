import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import {
  render,
  screen,
  fireEvent,
  waitFor,
  within,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AccessKeys } from "./AccessKeys";
import { api, ApiError, type Passkey, type PasskeysAnswer } from "@/lib/api";
import { toast } from "@/components/ui/sonner";

vi.mock("@/components/ui/sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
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
  public_name: "mariner.example",
  keys: [],
  ...more,
});

const OPTIONS = {
  challenge: "AQID",
  rp: { id: "mariner.example", name: "Mariner" },
  user: { id: "BAUG", name: "mariner", displayName: "Mariner" },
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

const renderIt = () =>
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <AccessKeys />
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
    browserCan(vi.fn());
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("says what an access key is, without promising to sign in with it yet", async () => {
    vi.spyOn(api, "passkeys").mockResolvedValue(answer());
    renderIt();
    expect(await screen.findByText(/fingerprint, face or code/)).toBeVisible();
    expect(screen.getByText(/coming soon/)).toBeInTheDocument();
  });

  it("says that it needs a public name, and shows no form", async () => {
    vi.spyOn(api, "passkeys").mockResolvedValue(
      answer({ possible: false, usable_here: false, public_name: null }),
    );
    renderIt();
    expect(
      await screen.findByText(/reached by a public name, with a certificate/),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();
  });

  it("lists the keys but cannot add one when not opened at the public name", async () => {
    vi.spyOn(api, "passkeys").mockResolvedValue(
      answer({ usable_here: false, keys: [phone] }),
    );
    renderIt();
    expect(await screen.findByText("My phone")).toBeInTheDocument();
    expect(screen.getByText(/https:\/\/mariner\.example/)).toBeInTheDocument();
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
    const list = await screen.findByRole("list", { name: "Access keys held" });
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
        name: "Remove the access key Laptop",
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
    it("asks the device, then tells Mariner what it made", async () => {
      const create = vi.fn().mockResolvedValue(made());
      browserCan(create);
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      const start = vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      const finish = vi.spyOn(api, "finishPasskey").mockResolvedValue([phone]);
      renderIt();
      await screen.findByText("No access key yet.");
      const name = screen.getByLabelText("Name of the key (optional)");
      expect(name).toHaveAttribute("maxlength", "40");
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

    it("leaves the name out when there is none", async () => {
      browserCan(vi.fn().mockResolvedValue(made()));
      vi.spyOn(api, "passkeys").mockResolvedValue(answer());
      const start = vi.spyOn(api, "startPasskey").mockResolvedValue(OPTIONS);
      vi.spyOn(api, "finishPasskey").mockResolvedValue([phone]);
      renderIt();
      await screen.findByText("No access key yet.");
      type("Current password", "pw");
      add();
      await waitFor(() => expect(start).toHaveBeenCalledWith("pw", undefined));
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
      const waiting = await screen.findByRole("button", {
        name: "Waiting for the device…",
      });
      expect(waiting).toBeDisabled();
      expect(document.querySelector('[aria-live="polite"]')).toHaveTextContent(
        "Waiting for the device…",
      );
      done(made());
      await screen.findByText("My phone");
      expect(
        screen.getByRole("button", { name: "Add an access key" }),
      ).toBeEnabled();
    });

    it.each([
      ["NotAllowedError", "Cancelled, or the device took too long."],
      [
        "InvalidStateError",
        "This device already holds an access key for Mariner.",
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
        ).toBeEnabled();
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

    it("says what Mariner refused after the device made the key", async () => {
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
      expect(await screen.findByRole("alert")).toHaveTextContent(
        "Not the same site.",
      );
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
        screen.getByRole("button", { name: "Remove the access key Laptop" }),
      );
      return screen.findByRole("dialog");
    };

    it("asks to confirm, names the key, asks the password, then refreshes the list", async () => {
      const remove = vi.spyOn(api, "removePasskey").mockResolvedValue([phone]);
      const dialog = await open();
      expect(
        within(dialog).getByText("Remove the access key Laptop?"),
      ).toBeInTheDocument();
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
        screen.getByText("Laptop", { selector: "span" }),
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
  });
});
