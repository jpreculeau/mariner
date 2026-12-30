import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import {
  render,
  screen,
  fireEvent,
  waitFor,
  act,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AccessProvider } from "./AccessProvider";
import { Gate } from "./Gate";
import { api, ApiError } from "@/lib/api";
import { LanguageProvider } from "@/lib/i18n";
import { useAccess } from "@/lib/access";
import { toast } from "@/components/ui/sonner";

function renderGate() {
  return render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <LanguageProvider>
        <AccessProvider>
          <Gate>
            <main id="content" tabIndex={-1}>
              <p>the printer's page</p>
            </main>
            <button onClick={() => api.printStatus().catch(() => {})}>
              ask
            </button>
          </Gate>
        </AccessProvider>
      </LanguageProvider>
    </QueryClientProvider>,
  );
}

const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

describe("Gate", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });
  afterEach(() => vi.restoreAllMocks());

  it("shows the page to who is signed in", async () => {
    vi.spyOn(api, "authState").mockResolvedValue({
      password_set: true,
      signed_in: true,
    });
    renderGate();
    expect(await screen.findByText("the printer's page")).toBeInTheDocument();
  });

  it("shows nothing of it while it finds out", () => {
    vi.spyOn(api, "authState").mockReturnValue(new Promise(() => {}));
    renderGate();
    expect(screen.queryByText("the printer's page")).toBeNull();
    expect(screen.getByRole("status")).toHaveTextContent("Opening Meepearl…");
  });

  describe("at the first visit", () => {
    beforeEach(() => {
      vi.spyOn(api, "authState").mockResolvedValue({
        password_set: false,
        signed_in: false,
      });
    });

    it("asks for a password to be chosen, and says what it is for", async () => {
      renderGate();
      expect(
        await screen.findByRole("heading", { name: "Choose a password" }),
      ).toBeInTheDocument();
      expect(screen.queryByText("the printer's page")).toBeNull();
      expect(document.title).toBe("Choose a password · Meepearl");
      // Typed twice: it cannot be read back.
      expect(screen.getByLabelText("New password")).toHaveAttribute(
        "autocomplete",
        "new-password",
      );
      expect(screen.getByLabelText("Repeat the password")).toHaveAttribute(
        "type",
        "password",
      );
      // Said before it is chosen: slicers are not asked for it.
      expect(screen.getByText(/Slicers/)).toBeInTheDocument();
    });

    it("does not send two passwords that differ", async () => {
      const choose = vi.spyOn(api, "choosePassword").mockResolvedValue();
      renderGate();
      await screen.findByRole("heading", { name: "Choose a password" });
      type("New password", "secret words");
      type("Repeat the password", "secret word");
      fireEvent.click(screen.getByRole("button", { name: "Set the password" }));

      expect(await screen.findByRole("alert")).toHaveTextContent(
        "The two passwords are not the same.",
      );
      expect(choose).not.toHaveBeenCalled();
      expect(document.activeElement).toBe(
        screen.getByLabelText("Repeat the password"),
      );
    });

    it("says by the field why one was not taken", async () => {
      vi.spyOn(api, "choosePassword").mockRejectedValue(
        new ApiError(
          400,
          "A password must have at least 14 characters.",
          "password_too_short",
        ),
      );
      renderGate();
      await screen.findByRole("heading", { name: "Choose a password" });
      type("New password", "short");
      type("Repeat the password", "short");
      fireEvent.click(screen.getByRole("button", { name: "Set the password" }));

      const alert = await screen.findByRole("alert");
      expect(alert).toHaveTextContent(
        "A password must have at least 14 characters.",
      );
      const field = screen.getByLabelText("New password");
      expect(field).toHaveAttribute("aria-invalid", "true");
      expect(field.getAttribute("aria-describedby")).toContain(alert.id);
      expect(document.activeElement).toBe(field);
    });

    it("opens the page once one is chosen", async () => {
      const choose = vi.spyOn(api, "choosePassword").mockResolvedValue();
      renderGate();
      await screen.findByRole("heading", { name: "Choose a password" });
      type("New password", "secret words");
      type("Repeat the password", "secret words");
      fireEvent.click(screen.getByRole("button", { name: "Set the password" }));

      expect(await screen.findByText("the printer's page")).toBeInTheDocument();
      expect(choose).toHaveBeenCalledWith("secret words");
    });
  });

  describe("when a password is set", () => {
    beforeEach(() => {
      vi.spyOn(api, "authState").mockResolvedValue({
        password_set: true,
        signed_in: false,
      });
    });

    it("asks for it", async () => {
      renderGate();
      expect(
        await screen.findByRole("heading", { name: "Sign in to Meepearl" }),
      ).toBeInTheDocument();
      expect(document.title).toBe("Sign in · Meepearl");
      const field = screen.getByLabelText("Password");
      expect(field).toHaveAttribute("autocomplete", "current-password");
      expect(field).toHaveAttribute("type", "password");
      // And says what to do when it is lost.
      expect(screen.getByText(/reset-password/)).toBeInTheDocument();
    });

    it("says that a password is wrong, and leaves it to be typed again", async () => {
      vi.spyOn(api, "signIn").mockRejectedValue(
        new ApiError(401, "This is not the password.", "wrong_password"),
      );
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      type("Password", "not the one");
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

      expect(await screen.findByRole("alert")).toHaveTextContent(
        "This is not the password.",
      );
      const field = screen.getByLabelText("Password");
      expect(field).toHaveAttribute("aria-invalid", "true");
      expect(document.activeElement).toBe(field);
      expect(screen.queryByText("the printer's page")).toBeNull();
      // And the button can be pressed again.
      expect(
        screen.getByRole("button", { name: "Sign in" }),
      ).not.toHaveAttribute("aria-disabled", "true");
    });

    it("sends it once however often the button is pressed", async () => {
      const signIn = vi
        .spyOn(api, "signIn")
        .mockReturnValue(new Promise(() => {}));
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      type("Password", "secret words");
      const button = screen.getByRole("button", { name: "Sign in" });
      fireEvent.click(button);
      fireEvent.click(button);
      expect(signIn).toHaveBeenCalledTimes(1);
      expect(
        await screen.findByRole("button", { name: "Signing in…" }),
      ).toHaveAttribute("aria-disabled", "true");
    });

    it("opens the page with the right one", async () => {
      vi.spyOn(api, "signIn").mockResolvedValue({ passwords: 0, codes: 0 });
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      type("Password", "secret words");
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
      expect(await screen.findByText("the printer's page")).toBeInTheDocument();
    });

    it("does not send an empty one", async () => {
      const signIn = vi
        .spyOn(api, "signIn")
        .mockResolvedValue({ passwords: 0, codes: 0 });
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
      expect(signIn).not.toHaveBeenCalled();
    });
  });

  it("asks for the password again when the server says the session is over", async () => {
    // Ended, or the password changed from another page.
    const realFetch = globalThis.fetch;
    const state = vi
      .spyOn(api, "authState")
      .mockResolvedValue({ password_set: true, signed_in: true });
    globalThis.fetch = vi
      .fn()
      .mockResolvedValue(
        new Response(
          JSON.stringify({ code: "login_required", description: "Sign in." }),
          { status: 401 },
        ),
      );
    try {
      renderGate();
      await screen.findByText("the printer's page");
      state.mockResolvedValue({ password_set: true, signed_in: false });

      fireEvent.click(screen.getByRole("button", { name: "ask" }));

      expect(
        await screen.findByRole("heading", { name: "Sign in to Meepearl" }),
      ).toBeInTheDocument();
      expect(screen.queryByText("the printer's page")).toBeNull();
    } finally {
      globalThis.fetch = realFetch;
    }
  });

  it("says that Meepearl cannot be reached, and lets it be tried again", async () => {
    const state = vi
      .spyOn(api, "authState")
      .mockRejectedValue(
        new ApiError(0, "Meepearl cannot be reached.", "network"),
      );
    renderGate();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Meepearl cannot be reached",
    );
    state.mockResolvedValue({ password_set: true, signed_in: true });
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() =>
      expect(screen.getByText("the printer's page")).toBeInTheDocument(),
    );
  });

  it("asks in French of a French reader", async () => {
    vi.spyOn(navigator, "languages", "get").mockReturnValue(["fr-FR"]);
    vi.spyOn(api, "authState").mockResolvedValue({
      password_set: true,
      signed_in: false,
    });
    renderGate();
    expect(
      await screen.findByRole("heading", { name: "Connexion à Meepearl" }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Mot de passe")).toBeInTheDocument();
  });

  it("says that it is shut when Meepearl cannot reach what it keeps", async () => {
    // Not for want of a password: nothing is offered to be chosen.
    vi.spyOn(api, "authState").mockResolvedValue({
      password_set: true,
      signed_in: false,
      unavailable: true,
    });
    renderGate();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Meepearl cannot open its page",
    );
    expect(screen.queryByLabelText("Password")).toBeNull();
    expect(screen.queryByLabelText("New password")).toBeNull();
    expect(document.title).toBe("Meepearl cannot open its page · Meepearl");
  });

  it("puts focus in the page once signed in", async () => {
    // The form goes: without this, focus would be nowhere and nothing
    // would say that it worked.
    vi.spyOn(api, "authState").mockResolvedValue({
      password_set: true,
      signed_in: false,
    });
    vi.spyOn(api, "signIn").mockResolvedValue({ passwords: 0, codes: 0 });
    renderGate();
    await screen.findByRole("heading", { name: "Sign in to Meepearl" });
    type("Password", "secret words");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await screen.findByText("the printer's page");
    await waitFor(() =>
      expect(document.activeElement).toBe(document.getElementById("content")),
    );
  });

  it("does not take focus in a page that opens signed in", async () => {
    vi.spyOn(api, "authState").mockResolvedValue({
      password_set: true,
      signed_in: true,
    });
    renderGate();
    await screen.findByText("the printer's page");
    expect(document.activeElement).toBe(document.body);
  });

  it("says that no password was given, rather than do nothing", async () => {
    vi.spyOn(api, "authState").mockResolvedValue({
      password_set: true,
      signed_in: false,
    });
    renderGate();
    await screen.findByRole("heading", { name: "Sign in to Meepearl" });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "No password was given.",
    );
    expect(screen.getByLabelText("Password")).toHaveAttribute(
      "aria-invalid",
      "true",
    );
    expect(document.activeElement).toBe(screen.getByLabelText("Password"));
  });

  it("says why the form is back when the session ended under the reader", async () => {
    const realFetch = globalThis.fetch;
    const state = vi
      .spyOn(api, "authState")
      .mockResolvedValue({ password_set: true, signed_in: true });
    globalThis.fetch = vi
      .fn()
      .mockResolvedValue(
        new Response(
          JSON.stringify({ code: "login_required", description: "Sign in." }),
          { status: 401 },
        ),
      );
    try {
      renderGate();
      await screen.findByText("the printer's page");
      state.mockResolvedValue({ password_set: true, signed_in: false });
      fireEvent.click(screen.getByRole("button", { name: "ask" }));
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      expect(
        screen.getByText("Your session is over. Sign in again."),
      ).toBeInTheDocument();
    } finally {
      globalThis.fetch = realFetch;
    }
  });

  it("does not say so to who opens the page signed out", async () => {
    vi.spyOn(api, "authState").mockResolvedValue({
      password_set: true,
      signed_in: false,
    });
    renderGate();
    await screen.findByRole("heading", { name: "Sign in to Meepearl" });
    expect(screen.queryByText(/Your session is over/)).toBeNull();
  });

  it("shows that it is trying again, and names the page meanwhile", async () => {
    const state = vi
      .spyOn(api, "authState")
      .mockRejectedValue(
        new ApiError(0, "Meepearl cannot be reached.", "network"),
      );
    renderGate();
    await screen.findByRole("alert");
    expect(document.title).toBe("Meepearl cannot be reached · Meepearl");
    state.mockReturnValue(new Promise(() => {}));
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    // Said, where the same message unchanged would say nothing.
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Opening Meepearl…",
    );
  });

  it("keeps the words of its button on one line", async () => {
    vi.spyOn(api, "authState").mockResolvedValue({
      password_set: false,
      signed_in: false,
    });
    renderGate();
    expect(
      await screen.findByRole("button", { name: "Set the password" }),
    ).toHaveClass("whitespace-nowrap");
  });

  it("says what the server said, when it answered that it will not", async () => {
    // Reached, under a name it does not answer to: its words say what
    // to add to its configuration. "Check that it is switched on" would
    // send the reader the wrong way.
    vi.spyOn(api, "authState").mockRejectedValue(
      new ApiError(
        403,
        "Meepearl does not answer to the name printer.example. Add it to allowed_hosts.",
        "host_not_allowed",
      ),
    );
    renderGate();
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Add it to allowed_hosts");
    expect(alert).not.toHaveTextContent("switched on");
    // The tab says the same as the page.
    expect(document.title).toBe("Meepearl did not open its page · Meepearl");
  });

  it("tries again by itself while Meepearl cannot be reached", async () => {
    // As its message says: someone who opened the page while the
    // computer was starting is let in when it has.
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const state = vi
        .spyOn(api, "authState")
        .mockRejectedValue(
          new ApiError(0, "Meepearl cannot be reached.", "network"),
        );
      renderGate();
      await screen.findByRole("alert");
      state.mockResolvedValue({ password_set: true, signed_in: true });
      // Without a flicker of "Opening…" at each try.
      await vi.advanceTimersByTimeAsync(5500);
      expect(await screen.findByText("the printer's page")).toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });

  it("keeps saying that it cannot be reached while it tries by itself", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const state = vi
        .spyOn(api, "authState")
        .mockRejectedValue(
          new ApiError(0, "Meepearl cannot be reached.", "network"),
        );
      renderGate();
      await screen.findByRole("alert");
      state.mockReturnValue(new Promise(() => {}));
      await vi.advanceTimersByTimeAsync(5500);
      expect(screen.getByRole("alert")).toHaveTextContent(
        "Meepearl cannot be reached",
      );
      expect(screen.queryByRole("status")).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it("puts an error into the language the page is changed to", async () => {
    vi.spyOn(api, "authState").mockResolvedValue({
      password_set: true,
      signed_in: false,
    });
    vi.spyOn(api, "signIn").mockRejectedValue(
      new ApiError(401, "This is not the password.", "wrong_password"),
    );
    renderGate();
    await screen.findByRole("heading", { name: "Sign in to Meepearl" });
    type("Password", "not the one");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await screen.findByRole("alert");

    fireEvent.click(screen.getByRole("button", { name: "Appearance" }));
    fireEvent.click(await screen.findByRole("button", { name: "Français" }));

    expect(
      screen.getByText("Ce n'est pas le mot de passe."),
    ).toBeInTheDocument();
  });

  it("keeps nothing of what was fetched before, once signed in or out", async () => {
    // It belonged to no session, or to another.
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    vi.spyOn(api, "authState").mockResolvedValue({
      password_set: true,
      signed_in: false,
    });
    vi.spyOn(api, "signIn").mockResolvedValue({ passwords: 0, codes: 0 });
    vi.spyOn(api, "signOut").mockResolvedValue();
    let leave: () => Promise<void> = async () => {};
    function Leave() {
      leave = useAccess().signOut;
      return null;
    }
    render(
      <QueryClientProvider client={client}>
        <LanguageProvider>
          <AccessProvider>
            <Leave />
            <Gate>
              <p>the printer's page</p>
            </Gate>
          </AccessProvider>
        </LanguageProvider>
      </QueryClientProvider>,
    );
    await screen.findByRole("heading", { name: "Sign in to Meepearl" });
    client.setQueryData(["files", "."], { files: [], directories: [] });
    type("Password", "secret words");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await screen.findByText("the printer's page");
    expect(client.getQueryData(["files", "."])).toBeUndefined();

    client.setQueryData(["files", "."], { files: [], directories: [] });
    await act(() => leave());
    await screen.findByRole("heading", { name: "Sign in to Meepearl" });
    expect(client.getQueryData(["files", "."])).toBeUndefined();
  });

  it("a sign-out that is not kept still leaves the page signed out and says why", async () => {
    // The browser is signed out at once; only keeping it failed.
    const sentence =
      "This browser is signed out, but Meepearl could not save that: the folder where it keeps its password and settings cannot be written to. The drive may be full or read-only.";
    vi.spyOn(api, "authState").mockResolvedValue({
      password_set: true,
      signed_in: true,
    });
    vi.spyOn(api, "signOut").mockRejectedValue(
      new ApiError(500, sentence, "signed_out_not_kept"),
    );
    let leave: () => Promise<void> = async () => {};
    function Leave() {
      leave = useAccess().signOut;
      return null;
    }
    render(
      <QueryClientProvider
        client={
          new QueryClient({ defaultOptions: { queries: { retry: false } } })
        }
      >
        <LanguageProvider>
          <AccessProvider>
            <Leave />
            <Gate>
              <p>the printer's page</p>
            </Gate>
          </AccessProvider>
        </LanguageProvider>
      </QueryClientProvider>,
    );
    await screen.findByText("the printer's page");
    let said: unknown;
    await act(() =>
      leave().catch((failure) => {
        said = failure;
      }),
    );
    await screen.findByRole("heading", { name: "Sign in to Meepearl" });
    expect(said).toBeInstanceOf(ApiError);
    expect((said as ApiError).code).toBe("signed_out_not_kept");
    expect((said as ApiError).message).toBe(sentence);
  });

  it("asks again where it stands when a password was chosen meanwhile", async () => {
    // From another tab or device: the form to choose one would stay,
    // with nothing to do but reload.
    const state = vi
      .spyOn(api, "authState")
      .mockResolvedValue({ password_set: false, signed_in: false });
    vi.spyOn(api, "choosePassword").mockRejectedValue(
      new ApiError(
        409,
        "A password has already been chosen.",
        "password_already_set",
      ),
    );
    renderGate();
    await screen.findByRole("heading", { name: "Choose a password" });
    state.mockResolvedValue({ password_set: true, signed_in: false });
    type("New password", "secret words");
    type("Repeat the password", "secret words");
    fireEvent.click(screen.getByRole("button", { name: "Set the password" }));
    expect(
      await screen.findByRole("heading", { name: "Sign in to Meepearl" }),
    ).toBeInTheDocument();
  });

  it("ties what it says of the session to the field that takes focus", async () => {
    const realFetch = globalThis.fetch;
    const state = vi
      .spyOn(api, "authState")
      .mockResolvedValue({ password_set: true, signed_in: true });
    globalThis.fetch = vi
      .fn()
      .mockResolvedValue(
        new Response(
          JSON.stringify({ code: "login_required", description: "Sign in." }),
          { status: 401 },
        ),
      );
    try {
      renderGate();
      await screen.findByText("the printer's page");
      state.mockResolvedValue({ password_set: true, signed_in: false });
      fireEvent.click(screen.getByRole("button", { name: "ask" }));
      const field = await screen.findByLabelText("Password");
      expect(field).toHaveAccessibleDescription(
        "Your session is over. Sign in again.",
      );
    } finally {
      globalThis.fetch = realFetch;
    }
  });

  it("goes on asking while the page is shut", async () => {
    // Put right and restarted, Meepearl opens it without a reload.
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const state = vi.spyOn(api, "authState").mockResolvedValue({
        password_set: true,
        signed_in: false,
        unavailable: true,
      });
      renderGate();
      await screen.findByRole("alert");
      state.mockResolvedValue({ password_set: true, signed_in: false });
      await vi.advanceTimersByTimeAsync(5500);
      expect(
        await screen.findByRole("heading", { name: "Sign in to Meepearl" }),
      ).toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });

  it("keeps the keyboard's place when another try is asked for", async () => {
    vi.spyOn(api, "authState").mockRejectedValue(
      new ApiError(0, "Meepearl cannot be reached.", "network"),
    );
    renderGate();
    const again = await screen.findByRole("button", { name: "Try again" });
    again.focus();
    fireEvent.click(again);
    await waitFor(() =>
      expect(document.activeElement).toBe(document.getElementById("content")),
    );
    // Still not reached: back on the button, to press it again.
    await waitFor(() =>
      expect(document.activeElement).toBe(
        screen.getByRole("button", { name: "Try again" }),
      ),
    );
  });

  it("enters when another tab of the browser signs in", async () => {
    const state = vi
      .spyOn(api, "authState")
      .mockResolvedValue({ password_set: true, signed_in: false });
    renderGate();
    await screen.findByRole("heading", { name: "Sign in to Meepearl" });
    state.mockResolvedValue({ password_set: true, signed_in: true });
    act(() => {
      window.dispatchEvent(
        new StorageEvent("storage", {
          key: "meepearl-page-key",
          newValue: "another-tab",
        }),
      );
    });
    expect(await screen.findByText("the printer's page")).toBeInTheDocument();
  });

  it("gives the screen it opens on a heading", () => {
    vi.spyOn(api, "authState").mockReturnValue(new Promise(() => {}));
    renderGate();
    expect(
      screen.getByRole("heading", { level: 1, name: "Opening Meepearl…" }),
    ).toBeInTheDocument();
  });

  it("says again what it said, when the form is sent again as it was", async () => {
    // Left in place, nothing would be announced the second time.
    vi.spyOn(api, "authState").mockResolvedValue({
      password_set: true,
      signed_in: false,
    });
    renderGate();
    await screen.findByRole("heading", { name: "Sign in to Meepearl" });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    const first = await screen.findByRole("alert");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(screen.getByRole("alert")).not.toBe(first));
    expect(screen.getByRole("alert")).toHaveTextContent(
      "No password was given.",
    );
  });

  it("is not put back on the form by an answer asked for before signing in", async () => {
    let answer: (state: {
      password_set: boolean;
      signed_in: boolean;
    }) => void = () => {};
    const state = vi
      .spyOn(api, "authState")
      .mockResolvedValue({ password_set: true, signed_in: false });
    vi.spyOn(api, "signIn").mockResolvedValue({ passwords: 0, codes: 0 });
    renderGate();
    await screen.findByRole("heading", { name: "Sign in to Meepearl" });
    // Asked again, and slow to answer.
    state.mockReturnValue(
      new Promise((resolve) => {
        answer = resolve;
      }),
    );
    act(() => {
      window.dispatchEvent(
        new StorageEvent("storage", { key: "meepearl-page-key" }),
      );
    });
    await waitFor(() => expect(state).toHaveBeenCalledTimes(2));
    type("Password", "secret words");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await screen.findByText("the printer's page");

    await act(async () => {
      answer({ password_set: true, signed_in: false });
      await new Promise((resolve) => setTimeout(resolve, 20));
    });

    expect(screen.getByText("the printer's page")).toBeInTheDocument();
  });

  describe("with a way out in the page", () => {
    let leave: () => Promise<void>;
    function Leave() {
      leave = useAccess().signOut;
      return null;
    }
    const renderWithLeave = () =>
      render(
        <QueryClientProvider
          client={
            new QueryClient({ defaultOptions: { queries: { retry: false } } })
          }
        >
          <LanguageProvider>
            <AccessProvider>
              <Leave />
              <Gate>
                <p>the printer's page</p>
              </Gate>
            </AccessProvider>
          </LanguageProvider>
        </QueryClientProvider>,
      );

    it("does not say that the session is over to who signed out", async () => {
      vi.spyOn(api, "authState").mockResolvedValue({
        password_set: true,
        signed_in: true,
      });
      vi.spyOn(api, "signOut").mockResolvedValue();
      renderWithLeave();
      await screen.findByText("the printer's page");
      await act(() => leave());
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      expect(screen.queryByText(/Your session is over/)).toBeNull();
    });

    it("takes away what was said before signing in", async () => {
      const dismiss = vi.spyOn(toast, "dismiss");
      vi.spyOn(api, "authState").mockResolvedValue({
        password_set: true,
        signed_in: false,
      });
      vi.spyOn(api, "signIn").mockResolvedValue({ passwords: 0, codes: 0 });
      renderWithLeave();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      type("Password", "secret words");
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
      await screen.findByText("the printer's page");
      expect(dismiss).toHaveBeenCalled();
    });
  });

  it("asks where it stands twice a day in a page left open", async () => {
    // The month a session lasts starts again each time.
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const state = vi
        .spyOn(api, "authState")
        .mockResolvedValue({ password_set: true, signed_in: true });
      renderGate();
      await screen.findByText("the printer's page");
      expect(state).toHaveBeenCalledTimes(1);
      await vi.advanceTimersByTimeAsync(12 * 60 * 60 * 1000 + 1000);
      expect(state).toHaveBeenCalledTimes(2);
    } finally {
      vi.useRealTimers();
    }
  });

  it("marks no field as wrong for what is not about the password", async () => {
    vi.spyOn(api, "authState").mockResolvedValue({
      password_set: true,
      signed_in: false,
    });
    vi.spyOn(api, "signIn").mockRejectedValue(
      new ApiError(0, "Meepearl cannot be reached.", "network"),
    );
    renderGate();
    await screen.findByRole("heading", { name: "Sign in to Meepearl" });
    type("Password", "secret words");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /cannot be reached/,
    );
    expect(screen.getByLabelText("Password")).toHaveAttribute(
      "aria-invalid",
      "false",
    );
    // Read with the field all the same, where focus is.
    expect(screen.getByLabelText("Password")).toHaveAccessibleDescription(
      /cannot be reached/,
    );
    expect(document.activeElement).toBe(screen.getByLabelText("Password"));
    // Said again when it happens again.
    const said = screen.getByRole("alert");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(screen.getByRole("alert")).not.toBe(said));
  });

  it("empties the form when it becomes the other one", async () => {
    // What was typed to sign in is not a password being chosen.
    const state = vi
      .spyOn(api, "authState")
      .mockResolvedValue({ password_set: true, signed_in: false });
    vi.spyOn(api, "signIn").mockRejectedValue(
      new ApiError(401, "No password has been chosen yet.", "password_not_set"),
    );
    renderGate();
    await screen.findByRole("heading", { name: "Sign in to Meepearl" });
    type("Password", "secret words");
    state.mockResolvedValue({ password_set: false, signed_in: false });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await screen.findByRole("heading", { name: "Choose a password" });
    expect(screen.getByLabelText("New password")).toHaveValue("");
    expect(screen.getByLabelText("New password")).toHaveAttribute(
      "aria-invalid",
      "false",
    );
    // Why it is another form is still said.
    expect(screen.getByRole("alert")).toHaveTextContent(
      "No password has been chosen yet.",
    );
  });

  it("gives the keyboard a place when the page opens after another try", async () => {
    const state = vi
      .spyOn(api, "authState")
      .mockRejectedValue(
        new ApiError(0, "Meepearl cannot be reached.", "network"),
      );
    renderGate();
    const again = await screen.findByRole("button", { name: "Try again" });
    again.focus();
    state.mockResolvedValue({ password_set: true, signed_in: true });
    fireEvent.click(again);
    await screen.findByText("the printer's page");
    await waitFor(() =>
      expect(document.activeElement).toBe(document.getElementById("content")),
    );
  });

  it("gives the keyboard a place when a form gives way to Meepearl being shut", async () => {
    const state = vi
      .spyOn(api, "authState")
      .mockResolvedValue({ password_set: true, signed_in: false });
    vi.spyOn(api, "signIn").mockImplementation(async () => {
      state.mockResolvedValue({
        password_set: true,
        signed_in: false,
        unavailable: true,
      });
      window.dispatchEvent(
        new StorageEvent("storage", { key: "meepearl-page-key" }),
      );
      throw new ApiError(
        503,
        "Meepearl cannot use the folder.",
        "state_unavailable",
      );
    });
    renderGate();
    await screen.findByRole("heading", { name: "Sign in to Meepearl" });
    type("Password", "secret words");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await screen.findByText(/Meepearl cannot open its page/);
    await waitFor(() =>
      expect(document.activeElement).toBe(document.getElementById("content")),
    );
    // Said by the screen alone.
    expect(screen.getAllByRole("alert")).toHaveLength(1);
  });

  describe("under a page that is open", () => {
    const realFetch = globalThis.fetch;
    afterEach(() => {
      globalThis.fetch = realFetch;
    });
    const refuseWith = (status: number, code: string) => {
      globalThis.fetch = vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ code, description: "No." }), {
          status,
        }),
      );
    };

    it("says that the password was cleared, to who is asked to choose one", async () => {
      const state = vi
        .spyOn(api, "authState")
        .mockResolvedValue({ password_set: true, signed_in: true });
      refuseWith(401, "password_not_set");
      renderGate();
      await screen.findByText("the printer's page");
      state.mockResolvedValue({ password_set: false, signed_in: false });
      fireEvent.click(screen.getByRole("button", { name: "ask" }));
      await screen.findByRole("heading", { name: "Choose a password" });
      expect(
        screen.getByText("Meepearl's password was cleared. Choose a new one."),
      ).toBeInTheDocument();
      expect(screen.getByLabelText("New password")).toHaveAccessibleDescription(
        /was cleared/,
      );
    });

    it("does not say so at a first visit", async () => {
      vi.spyOn(api, "authState").mockResolvedValue({
        password_set: false,
        signed_in: false,
      });
      renderGate();
      await screen.findByRole("heading", { name: "Choose a password" });
      expect(screen.queryByText(/was cleared/)).toBeNull();
    });

    it("gives the keyboard a place when Meepearl shuts", async () => {
      const state = vi
        .spyOn(api, "authState")
        .mockResolvedValue({ password_set: true, signed_in: true });
      refuseWith(503, "state_unavailable");
      renderGate();
      await screen.findByText("the printer's page");
      state.mockResolvedValue({
        password_set: true,
        signed_in: false,
        unavailable: true,
      });
      const ask = screen.getByRole("button", { name: "ask" });
      ask.focus();
      fireEvent.click(ask);
      await screen.findByText(/Meepearl cannot open its page/);
      await waitFor(() =>
        expect(document.activeElement).toBe(document.getElementById("content")),
      );
    });

    it("keeps nothing of what was fetched under a page that shut", async () => {
      // Drawn again as it was when the page opens, it would say for a
      // moment that Meepearl cannot be reached.
      const client = new QueryClient({
        defaultOptions: { queries: { retry: false } },
      });
      const state = vi
        .spyOn(api, "authState")
        .mockResolvedValue({ password_set: true, signed_in: true });
      refuseWith(503, "state_unavailable");
      render(
        <QueryClientProvider client={client}>
          <LanguageProvider>
            <AccessProvider>
              <Gate>
                <p>the printer's page</p>
                <button onClick={() => api.printStatus().catch(() => {})}>
                  ask
                </button>
              </Gate>
            </AccessProvider>
          </LanguageProvider>
        </QueryClientProvider>,
      );
      await screen.findByText("the printer's page");
      client.setQueryData(["print_status"], { state: "idle" });
      state.mockResolvedValue({
        password_set: true,
        signed_in: false,
        unavailable: true,
      });
      fireEvent.click(screen.getByRole("button", { name: "ask" }));
      await screen.findByText(/Meepearl cannot open its page/);
      await waitFor(() =>
        expect(client.getQueryData(["print_status"])).toBeUndefined(),
      );
    });

    it("takes away what was said while it was shut, once it opens again", async () => {
      vi.useFakeTimers({ shouldAdvanceTime: true });
      try {
        const dismiss = vi.spyOn(toast, "dismiss");
        const state = vi.spyOn(api, "authState").mockResolvedValue({
          password_set: true,
          signed_in: false,
          unavailable: true,
        });
        renderGate();
        await screen.findByRole("alert");
        dismiss.mockClear();
        state.mockResolvedValue({ password_set: true, signed_in: true });
        await vi.advanceTimersByTimeAsync(5500);
        await screen.findByText("the printer's page");
        expect(dismiss).toHaveBeenCalled();
      } finally {
        vi.useRealTimers();
      }
    });
  });

  it("is not let back in by an answer asked for before signing out", async () => {
    let answer: (state: {
      password_set: boolean;
      signed_in: boolean;
    }) => void = () => {};
    const state = vi
      .spyOn(api, "authState")
      .mockResolvedValue({ password_set: true, signed_in: true });
    vi.spyOn(api, "signOut").mockResolvedValue();
    let leave: () => Promise<void> = async () => {};
    function Leave() {
      leave = useAccess().signOut;
      return null;
    }
    render(
      <QueryClientProvider
        client={
          new QueryClient({ defaultOptions: { queries: { retry: false } } })
        }
      >
        <LanguageProvider>
          <AccessProvider>
            <Leave />
            <Gate>
              <p>the printer's page</p>
            </Gate>
          </AccessProvider>
        </LanguageProvider>
      </QueryClientProvider>,
    );
    await screen.findByText("the printer's page");
    state.mockReturnValue(
      new Promise((resolve) => {
        answer = resolve;
      }),
    );
    act(() => {
      window.dispatchEvent(
        new StorageEvent("storage", { key: "meepearl-page-key" }),
      );
    });
    await waitFor(() => expect(state).toHaveBeenCalledTimes(2));
    await act(() => leave());
    await screen.findByRole("heading", { name: "Sign in to Meepearl" });

    await act(async () => {
      answer({ password_set: true, signed_in: true });
      await new Promise((resolve) => setTimeout(resolve, 20));
    });

    expect(screen.queryByText("the printer's page")).toBeNull();
  });

  describe("seen from the Internet", () => {
    const from = (more: object) =>
      vi.spyOn(api, "authState").mockResolvedValue({
        password_set: true,
        signed_in: false,
        from_internet: true,
        ...more,
      });

    it("asks for the code besides the password", async () => {
      from({ code_set: true });
      const signIn = vi
        .spyOn(api, "signIn")
        .mockResolvedValue({ passwords: 0, codes: 0 });
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      const code = screen.getByLabelText("One-time code");
      expect(code).toHaveAttribute("autocomplete", "one-time-code");
      expect(code).toHaveAttribute("inputmode", "numeric");
      type("Password", "correct horse battery");
      type("One-time code", "287 082");
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
      await waitFor(() =>
        expect(signIn).toHaveBeenCalledWith("correct horse battery", "287 082"),
      );
    });

    it("does not send the password without the code", async () => {
      from({ code_set: true });
      const signIn = vi
        .spyOn(api, "signIn")
        .mockResolvedValue({ passwords: 0, codes: 0 });
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      type("Password", "correct horse battery");
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
      expect(await screen.findByRole("alert")).toHaveTextContent(
        "Type the code your phone gives.",
      );
      const code = screen.getByLabelText("One-time code");
      expect(code).toHaveAttribute("aria-invalid", "true");
      expect(document.activeElement).toBe(code);
      expect(signIn).not.toHaveBeenCalled();
    });

    it("does not say which of the two was wrong", async () => {
      from({ code_set: true });
      vi.spyOn(api, "signIn").mockRejectedValue(
        new ApiError(
          401,
          "This is not the password, or not the current one-time code.",
          "wrong_password",
        ),
      );
      vi.spyOn(navigator, "languages", "get").mockReturnValue(["fr-FR"]);
      renderGate();
      await screen.findByRole("heading", { name: "Connexion à Meepearl" });
      type("Mot de passe", "correct horse battery");
      type("Code à usage unique", "000000");
      fireEvent.click(screen.getByRole("button", { name: "Se connecter" }));
      expect(await screen.findByRole("alert")).toHaveTextContent(
        // (The space before the colon is a narrow one, which is not compared.)
        "s'il a déjà servi, attendez le suivant.",
      );
      // Neither field is marked: it may be either.
      expect(screen.getByLabelText("Mot de passe")).toHaveAttribute(
        "aria-invalid",
        "false",
      );
    });

    it("keeps a code that may still serve when the two are refused", async () => {
      from({ code_set: true });
      vi.spyOn(api, "signIn").mockRejectedValue(
        new ApiError(401, "This is not the password.", "wrong_password"),
      );
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      type("Password", "correct horse battery");
      type("One-time code", "287082");
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
      await screen.findByRole("alert");
      // A slip in the password: the code is not to be typed again.
      expect(screen.getByLabelText("One-time code")).toHaveValue("287082");
    });

    it("says that sign-in is closed until somebody signs in at home", async () => {
      from({ code_set: true });
      vi.spyOn(api, "signIn").mockRejectedValue(
        new ApiError(
          403,
          "Signing in from the Internet is closed…",
          "code_locked",
        ),
      );
      vi.spyOn(navigator, "languages", "get").mockReturnValue(["fr-FR"]);
      renderGate();
      await screen.findByRole("heading", { name: "Connexion à Meepearl" });
      type("Mot de passe", "correct horse battery");
      type("Code à usage unique", "287082");
      fireEvent.click(screen.getByRole("button", { name: "Se connecter" }));
      expect(await screen.findByRole("alert")).toHaveTextContent(
        /fermée, après trop de tentatives échouées, jusqu'à ce que quelqu'un se connecte depuis le réseau local/,
      );
    });

    it("lets one who has come home ask again", async () => {
      const state = from({ code_set: false });
      renderGate();
      await screen.findByRole("heading", {
        name: "Signing in from the Internet is not set up",
      });
      state.mockResolvedValue({
        password_set: true,
        signed_in: false,
        from_internet: false,
        code_set: false,
      });
      fireEvent.click(screen.getByRole("button", { name: "Try again" }));
      expect(await screen.findByLabelText("Password")).toBeInTheDocument();
    });

    it("asks for no code on the local network", async () => {
      vi.spyOn(api, "authState").mockResolvedValue({
        password_set: true,
        signed_in: false,
        from_internet: false,
        code_set: true,
      });
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      expect(screen.queryByLabelText("One-time code")).toBeNull();
    });

    it("says that no code is set up, in place of a form that cannot serve", async () => {
      from({ code_set: false });
      renderGate();
      expect(
        await screen.findByRole("heading", {
          name: "Signing in from the Internet is not set up",
        }),
      ).toBeInTheDocument();
      expect(screen.queryByLabelText("Password")).toBeNull();
      expect(screen.getByText(/one-time code/)).toBeInTheDocument();
    });

    it("does not offer to choose the password from there", async () => {
      vi.spyOn(api, "authState").mockResolvedValue({
        password_set: false,
        signed_in: false,
        from_internet: true,
        code_set: false,
      });
      renderGate();
      expect(
        await screen.findByRole("heading", {
          name: "Meepearl is not set up yet",
        }),
      ).toBeInTheDocument();
      expect(screen.queryByLabelText("New password")).toBeNull();
    });
  });

  describe("once signed in", () => {
    it("says that somebody tried while the owner was away", async () => {
      vi.spyOn(api, "authState").mockResolvedValue({
        password_set: true,
        signed_in: false,
      });
      vi.spyOn(api, "signIn").mockResolvedValue({ passwords: 3, codes: 0 });
      // Told plainly, to be read and closed: not as something gone wrong.
      const alarm = vi.spyOn(toast, "error");
      const said = vi.spyOn(toast, "notice");
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      type("Password", "correct horse battery");
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
      await waitFor(() =>
        expect(said).toHaveBeenCalledWith(
          "3 wrong passwords were sent since your previous visit. See Settings, Access, Recent sign-ins.",
        ),
      );
      expect(alarm).not.toHaveBeenCalled();
    });

    it("says it plainly when the password itself is known to somebody", async () => {
      vi.spyOn(api, "authState").mockResolvedValue({
        password_set: true,
        signed_in: false,
      });
      vi.spyOn(api, "signIn").mockResolvedValue({ passwords: 0, codes: 10 });
      const said = vi.spyOn(toast, "error");
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      type("Password", "correct horse battery");
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
      await waitFor(() =>
        expect(said).toHaveBeenCalledWith(
          "The right password was sent 10 times with a wrong one-time code since your previous visit. If that was not you mistyping a code, or using one a second time, somebody else knows your password: change it in Settings.",
        ),
      );
      expect(said).toHaveBeenCalledTimes(1);
    });

    it("says that there were more than is remembered", async () => {
      vi.spyOn(api, "authState").mockResolvedValue({
        password_set: true,
        signed_in: false,
      });
      vi.spyOn(api, "signIn").mockResolvedValue({
        passwords: 50,
        codes: 0,
        orMore: true,
      });
      const said = vi.spyOn(toast, "notice");
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      type("Password", "correct horse battery");
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
      await waitFor(() =>
        expect(said).toHaveBeenCalledWith(
          "50 wrong passwords or more were sent since your previous visit. See Settings, Access, Recent sign-ins.",
        ),
      );
    });

    it("says that there were some when the count is lost, with older lines dropped", async () => {
      vi.spyOn(api, "authState").mockResolvedValue({
        password_set: true,
        signed_in: false,
      });
      vi.spyOn(api, "signIn").mockResolvedValue({
        passwords: 0,
        codes: 0,
        orMore: true,
      });
      const said = vi.spyOn(toast, "notice");
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      type("Password", "correct horse battery");
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
      await waitFor(() =>
        expect(said).toHaveBeenCalledWith(
          "Wrong passwords were sent since your previous visit, too many for Meepearl to keep count. See Settings, Access, Recent sign-ins.",
        ),
      );
    });

    it("says nothing of it when the count is zero and nothing was dropped", async () => {
      vi.spyOn(api, "authState").mockResolvedValue({
        password_set: true,
        signed_in: false,
      });
      vi.spyOn(api, "signIn").mockResolvedValue({
        passwords: 0,
        codes: 0,
        orMore: false,
      });
      const said = vi.spyOn(toast, "notice");
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      type("Password", "correct horse battery");
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
      await screen.findByText("the printer's page");
      expect(said).not.toHaveBeenCalled();
    });

    it("says nothing of it when nobody did", async () => {
      vi.spyOn(api, "authState").mockResolvedValue({
        password_set: true,
        signed_in: false,
      });
      vi.spyOn(api, "signIn").mockResolvedValue({ passwords: 0, codes: 0 });
      const said = vi.spyOn(toast, "error");
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      type("Password", "correct horse battery");
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
      await screen.findByText("the printer's page");
      expect(said).not.toHaveBeenCalled();
    });

    it("asks again where the page is seen from", async () => {
      // Signed in outside, the state was that of the Internet; home is
      // not the same.
      const state = vi.spyOn(api, "authState").mockResolvedValue({
        password_set: true,
        signed_in: false,
      });
      vi.spyOn(api, "signIn").mockResolvedValue({ passwords: 0, codes: 0 });
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      const asked = state.mock.calls.length;
      state.mockResolvedValue({ password_set: true, signed_in: true });
      type("Password", "correct horse battery");
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
      await waitFor(() =>
        expect(state.mock.calls.length).toBeGreaterThan(asked),
      );
    });
  });

  describe("with an access key", () => {
    const bytes = (...values: number[]) => new Uint8Array(values).buffer;
    const signed = (handle: ArrayBuffer | null = bytes(4, 5, 6)) => ({
      rawId: bytes(0xfb, 0xff, 0xfe),
      response: {
        clientDataJSON: bytes(1, 2, 3),
        authenticatorData: bytes(1, 2),
        signature: bytes(1),
        userHandle: handle,
      },
    });
    const asked = {
      challenge: "AQID",
      rpId: "meepearl.example",
      timeout: 120000,
      userVerification: "required" as const,
      allowCredentials: [],
    };
    const body = {
      challenge: "AQID",
      id: "-__-",
      client: "AQID",
      data: "AQI",
      signature: "AQ",
      userHandle: "BAUG",
    };
    const BUTTON = "Use an access key";

    function deviceCan(get: unknown) {
      vi.stubGlobal("PublicKeyCredential", function () {});
      Object.defineProperty(navigator, "credentials", {
        value: get === undefined ? undefined : { get },
        configurable: true,
      });
    }
    const state = (more: object = {}) =>
      vi.spyOn(api, "authState").mockResolvedValue({
        password_set: true,
        signed_in: false,
        passkeys_set: true,
        passkeys_here: true,
        password_here: true,
        ...more,
      });

    beforeEach(() => {
      deviceCan(vi.fn());
      vi.spyOn(api, "startKeySignIn").mockResolvedValue(asked);
    });
    afterEach(() => {
      vi.unstubAllGlobals();
      Object.defineProperty(navigator, "credentials", {
        value: undefined,
        configurable: true,
      });
    });

    const click = () =>
      fireEvent.click(screen.getByRole("button", { name: BUTTON }));
    const shown = () => screen.findByRole("button", { name: BUTTON });

    it("offers the key above the password, with what separates them", async () => {
      state();
      renderGate();
      const button = await shown();
      expect(screen.getByText("or with the password")).toBeInTheDocument();
      expect(
        button.compareDocumentPosition(screen.getByLabelText("Password")) &
          Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
      // Not started by itself.
      expect(api.startKeySignIn).not.toHaveBeenCalled();
      expect(navigator.credentials.get).not.toHaveBeenCalled();
    });

    it.each([
      ["no key is kept", { passkeys_set: false }],
      ["the page is not at the public name", { passkeys_here: false }],
      ["the state does not say", { passkeys_set: undefined }],
    ])("does not offer it when %s", async (_why, more) => {
      state(more);
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      expect(screen.queryByRole("button", { name: BUTTON })).toBeNull();
      expect(screen.queryByText("or with the password")).toBeNull();
      expect(screen.getByLabelText("Password")).toBeInTheDocument();
    });

    it("does not offer it when the browser cannot sign in with one", async () => {
      deviceCan({});
      Object.defineProperty(navigator, "credentials", {
        value: {},
        configurable: true,
      });
      state();
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      expect(screen.queryByRole("button", { name: BUTTON })).toBeNull();
      expect(screen.queryByText("or with the password")).toBeNull();
    });

    it("never offers it where a password is to be chosen", async () => {
      state({ password_set: false });
      renderGate();
      await screen.findByRole("heading", { name: "Choose a password" });
      expect(screen.queryByRole("button", { name: BUTTON })).toBeNull();
    });

    it("takes the password form away where only keys are taken, and says so", async () => {
      state({ from_internet: true, code_set: true, password_here: false });
      renderGate();
      await shown();
      expect(
        screen.getByText(
          "From the Internet, you can sign in to Meepearl only with an access key.",
        ),
      ).toBeInTheDocument();
      expect(
        screen.getByRole("heading", { name: "Sign in to Meepearl" }),
      ).toBeInTheDocument();
      expect(document.title).toBe("Sign in · Meepearl");
      expect(screen.queryByLabelText("Password")).toBeNull();
      expect(screen.queryByLabelText("One-time code")).toBeNull();
      expect(screen.queryByText("or with the password")).toBeNull();
      expect(screen.queryByText(/Open Meepearl at its public name/)).toBeNull();
      expect(screen.queryByText(/This browser cannot use/)).toBeNull();
    });

    it("says to open the public name where only keys are taken and the page is not there", async () => {
      state({ password_here: false, passkeys_here: false });
      renderGate();
      await screen.findByText(
        "From the Internet, you can sign in to Meepearl only with an access key.",
      );
      expect(
        screen.getByText(
          "Open Meepearl at its public name to sign in with an access key, or sign in from the local network.",
        ),
      ).toBeInTheDocument();
      expect(screen.queryByRole("button", { name: BUTTON })).toBeNull();
      expect(screen.queryByLabelText("Password")).toBeNull();
    });

    it("says that the browser cannot where only keys are taken and it cannot", async () => {
      Object.defineProperty(navigator, "credentials", {
        value: {},
        configurable: true,
      });
      state({ password_here: false });
      renderGate();
      await screen.findByText(
        "From the Internet, you can sign in to Meepearl only with an access key.",
      );
      expect(
        screen.getByText(
          "This browser cannot use access keys: use another browser, or sign in from the local network.",
        ),
      ).toBeInTheDocument();
      expect(screen.queryByRole("button", { name: BUTTON })).toBeNull();
    });

    it("signs in with what the device signed, and opens the page", async () => {
      const get = vi.fn().mockResolvedValue(signed());
      deviceCan(get);
      const finish = vi
        .spyOn(api, "finishKeySignIn")
        .mockResolvedValue({ passwords: 0, codes: 0 });
      const said = state();
      renderGate();
      await shown();
      const before = said.mock.calls.length;
      said.mockResolvedValue({ password_set: true, signed_in: true });
      click();
      expect(await screen.findByText("the printer's page")).toBeInTheDocument();
      expect(api.startKeySignIn).toHaveBeenCalledTimes(1);
      const { publicKey } = get.mock.calls[0][0];
      expect(Array.from(new Uint8Array(publicKey.challenge))).toEqual([
        1, 2, 3,
      ]);
      expect(publicKey.rpId).toBe("meepearl.example");
      expect(publicKey.userVerification).toBe("required");
      expect(publicKey.allowCredentials).toEqual([]);
      expect(finish).toHaveBeenCalledTimes(1);
      expect(finish).toHaveBeenCalledWith(body);
      // Asked again where the page is seen from, as after a password.
      expect(said.mock.calls.length).toBeGreaterThan(before);
      // Focus goes to the page, as after the password form.
      await waitFor(() =>
        expect(document.activeElement).toBe(document.getElementById("content")),
      );
    });

    it("sends no user handle when the device gives none", async () => {
      deviceCan(vi.fn().mockResolvedValue(signed(new ArrayBuffer(0))));
      const finish = vi
        .spyOn(api, "finishKeySignIn")
        .mockResolvedValue({ passwords: 0, codes: 0 });
      state();
      renderGate();
      await shown();
      click();
      await waitFor(() => expect(finish).toHaveBeenCalled());
      expect(finish).toHaveBeenCalledWith({ ...body, userHandle: null });
    });

    it("says what was tried meanwhile, as a password does", async () => {
      deviceCan(vi.fn().mockResolvedValue(signed()));
      vi.spyOn(api, "finishKeySignIn").mockResolvedValue({
        passwords: 3,
        codes: 0,
      });
      const notice = vi.spyOn(toast, "notice");
      const alarm = vi.spyOn(toast, "error");
      const said = state();
      renderGate();
      await shown();
      said.mockResolvedValue({ password_set: true, signed_in: true });
      click();
      await waitFor(() =>
        expect(notice).toHaveBeenCalledWith(
          "3 wrong passwords were sent since your previous visit. See Settings, Access, Recent sign-ins.",
        ),
      );
      expect(alarm).not.toHaveBeenCalled();
    });

    it("says it plainly when the password itself is known to somebody", async () => {
      deviceCan(vi.fn().mockResolvedValue(signed()));
      vi.spyOn(api, "finishKeySignIn").mockResolvedValue({
        passwords: 0,
        codes: 2,
      });
      const alarm = vi.spyOn(toast, "error");
      const said = state();
      renderGate();
      await shown();
      said.mockResolvedValue({ password_set: true, signed_in: true });
      click();
      await waitFor(() => expect(alarm).toHaveBeenCalledTimes(1));
    });

    it("starts one sign-in however many times it is pressed", async () => {
      let answer: (value: unknown) => void = () => {};
      const get = vi.fn().mockReturnValue(
        new Promise((resolve) => {
          answer = resolve;
        }),
      );
      deviceCan(get);
      vi.spyOn(api, "finishKeySignIn").mockResolvedValue({
        passwords: 0,
        codes: 0,
      });
      state();
      renderGate();
      const button = await shown();
      fireEvent.click(button);
      fireEvent.click(button);
      fireEvent.click(button);
      await waitFor(() => expect(get).toHaveBeenCalledTimes(1));
      expect(api.startKeySignIn).toHaveBeenCalledTimes(1);
      answer(signed());
    });

    it("tells to follow the device, in a region that is there before, and shuts the button meanwhile", async () => {
      let answer: (value: unknown) => void = () => {};
      deviceCan(
        vi.fn().mockReturnValue(
          new Promise((resolve) => {
            answer = resolve;
          }),
        ),
      );
      vi.spyOn(api, "finishKeySignIn").mockResolvedValue({
        passwords: 0,
        codes: 0,
      });
      state();
      renderGate();
      const button = await shown();
      const region = button.parentElement!.querySelector("[aria-live=polite]")!;
      // Kept in the page, empty: a reader hears what is put in it.
      expect(region).toHaveTextContent("");
      expect(button).not.toHaveAttribute("aria-disabled");
      fireEvent.click(button);
      await waitFor(() =>
        expect(region).toHaveTextContent("Follow the prompts on your device…"),
      );
      expect(button).toHaveAttribute("aria-disabled", "true");
      expect(screen.getByRole("button", { name: BUTTON })).toBe(button);
      answer(null);
      await waitFor(() => expect(region).toHaveTextContent(""));
      expect(button).not.toHaveAttribute("aria-disabled");
    });

    it("says what a cancelled device did, and keeps focus on the button", async () => {
      deviceCan(
        vi.fn().mockRejectedValue(new DOMException("x", "NotAllowedError")),
      );
      const finish = vi.spyOn(api, "finishKeySignIn");
      state();
      renderGate();
      const button = await shown();
      click();
      const alert = await screen.findByRole("alert");
      expect(alert).toHaveTextContent(
        "You are not signed in: cancelled, refused by the browser, or the device took too long.",
      );
      expect(finish).not.toHaveBeenCalled();
      expect(document.activeElement).toBe(button);
      expect(button).not.toHaveAttribute("aria-disabled");
    });

    it("says only that the device could not, whatever it threw", async () => {
      deviceCan(vi.fn().mockRejectedValue(new TypeError("boom internal")));
      state();
      renderGate();
      await shown();
      click();
      const alert = await screen.findByRole("alert");
      expect(alert).toHaveTextContent("The device could not sign in.");
      expect(alert).not.toHaveTextContent("boom");
    });

    it("says the same of a device that gives nothing", async () => {
      deviceCan(vi.fn().mockResolvedValue(null));
      const finish = vi.spyOn(api, "finishKeySignIn");
      state();
      renderGate();
      await shown();
      click();
      expect(await screen.findByRole("alert")).toHaveTextContent(
        "The device could not sign in.",
      );
      expect(finish).not.toHaveBeenCalled();
    });

    it("says it again, announced again, when the same thing comes again", async () => {
      deviceCan(
        vi.fn().mockRejectedValue(new DOMException("x", "NotAllowedError")),
      );
      state();
      renderGate();
      await shown();
      click();
      const first = await screen.findByRole("alert");
      click();
      await waitFor(() => expect(screen.getByRole("alert")).not.toBe(first));
      expect(screen.getByRole("alert")).toHaveTextContent(
        "You are not signed in",
      );
    });

    it("clears what was said when it is tried again", async () => {
      const get = vi
        .fn()
        .mockRejectedValueOnce(new DOMException("x", "NotAllowedError"))
        .mockReturnValue(new Promise(() => {}));
      deviceCan(get);
      state();
      renderGate();
      await shown();
      click();
      await screen.findByRole("alert");
      click();
      await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
    });

    describe("when Meepearl refuses", () => {
      it.each<[string, number, string, string?]>([
        ["state_unavailable", 503, "Meepearl cannot reach what it keeps."],
        ["passkeys_unavailable", 409, "Access keys need a public name."],
        ["passkeys_not_here", 409, "Open the public name."],
        [
          "sign_in_closed",
          429,
          "Sign-in from the Internet is closed for 60 minutes.",
          // Worded by the page, for the key flow.
          "Too many failed sign-ins from the Internet: signing in from there is closed for now. Try again later, or sign in from the local network.",
        ],
        [
          "too_many_attempts",
          429,
          "Too many attempts. Wait 5 seconds.",
          "Too many attempts. Try again in 5 s.",
        ],
        ["malformed", 400, "What was sent is not what Meepearl expects."],
        ["passkey_sign_in_expired", 409, "This sign-in took too long."],
        [
          "passkey_copied",
          401,
          "The counter of this access key went backwards.",
        ],
      ])("says %s in its own words", async (code, status, words, said) => {
        deviceCan(vi.fn().mockResolvedValue(signed()));
        vi.spyOn(api, "finishKeySignIn").mockRejectedValue(
          new ApiError(status, words, code),
        );
        state();
        renderGate();
        const button = await shown();
        click();
        if (code === "state_unavailable") {
          // The screen that replaces the page says it: not said twice.
          await waitFor(() =>
            expect(button).not.toHaveAttribute("aria-disabled"),
          );
          expect(screen.queryByRole("alert")).toBeNull();
          return;
        }
        expect(await screen.findByRole("alert")).toHaveTextContent(
          said ?? words,
        );
        expect(document.activeElement).toBe(button);
      });

      it("says what a refusal at the start is, and asks nothing of the device", async () => {
        const get = vi.fn();
        deviceCan(get);
        vi.spyOn(api, "startKeySignIn").mockRejectedValue(
          new ApiError(
            429,
            "Too many attempts. Wait 5 seconds.",
            "too_many_attempts",
          ),
        );
        state();
        renderGate();
        await shown();
        click();
        expect(await screen.findByRole("alert")).toHaveTextContent(
          "Too many attempts. Try again in 5 s.",
        );
        expect(get).not.toHaveBeenCalled();
      });

      it("says in French from its code, as the rest of the page", async () => {
        vi.spyOn(navigator, "languages", "get").mockReturnValue(["fr-FR"]);
        deviceCan(vi.fn().mockResolvedValue(signed()));
        vi.spyOn(api, "finishKeySignIn").mockRejectedValue(
          new ApiError(
            409,
            "This sign-in took too long.",
            "passkey_sign_in_expired",
          ),
        );
        state();
        renderGate();
        fireEvent.click(
          await screen.findByRole("button", {
            name: "Utiliser une clé d'accès",
          }),
        );
        const alert = await screen.findByRole("alert");
        expect(alert.textContent).not.toContain("This sign-in");
        expect(alert.textContent).toMatch(/connexion/i);
      });

      it("adds, after a key that was not accepted, what to do instead", async () => {
        deviceCan(vi.fn().mockResolvedValue(signed()));
        vi.spyOn(api, "finishKeySignIn").mockRejectedValue(
          new ApiError(
            401,
            "This access key was not accepted.",
            "passkey_refused",
          ),
        );
        state();
        renderGate();
        await shown();
        click();
        const alert = await screen.findByRole("alert");
        expect(alert).toHaveTextContent(
          "This access key was not accepted. If this device holds no access key for this Meepearl, use the password or another device.",
        );
      });

      it("adds the local network where the password is not taken", async () => {
        deviceCan(vi.fn().mockResolvedValue(signed()));
        vi.spyOn(api, "finishKeySignIn").mockRejectedValue(
          new ApiError(
            401,
            "This access key was not accepted.",
            "passkey_refused",
          ),
        );
        state({ password_here: false });
        renderGate();
        await shown();
        click();
        const alert = await screen.findByRole("alert");
        expect(alert).toHaveTextContent(
          "This access key was not accepted. If this device holds no access key for this Meepearl, use another device, or sign in from the local network.",
        );
        expect(alert).not.toHaveTextContent("use the password");
      });

      it("adds nothing to the other refusals", async () => {
        deviceCan(vi.fn().mockResolvedValue(signed()));
        vi.spyOn(api, "finishKeySignIn").mockRejectedValue(
          new ApiError(
            401,
            "The counter of this access key went backwards.",
            "passkey_copied",
          ),
        );
        state();
        renderGate();
        await shown();
        click();
        const alert = await screen.findByRole("alert");
        expect(alert).not.toHaveTextContent("If this device holds no");
      });
    });

    it("asks again where it stands when a password is refused as the setting says", async () => {
      const said = state({ from_internet: true, code_set: true });
      vi.spyOn(api, "signIn").mockRejectedValue(
        new ApiError(
          403,
          "From the Internet, you can sign in to Meepearl only with an access key. Use one, or sign in from the local network.",
          "passkeys_only",
        ),
      );
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      const asked = said.mock.calls.length;
      said.mockResolvedValue({
        password_set: true,
        signed_in: false,
        from_internet: true,
        code_set: true,
        passkeys_set: true,
        passkeys_here: true,
        password_here: false,
      });
      type("Password", "correct horse battery");
      type("One-time code", "287082");
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
      await waitFor(() =>
        expect(said.mock.calls.length).toBeGreaterThan(asked),
      );
      // The form gives way to the sentence.
      expect(
        await screen.findByText(
          "From the Internet, you can sign in to Meepearl only with an access key.",
        ),
      ).toBeInTheDocument();
      expect(screen.queryByLabelText("Password")).toBeNull();
    });

    it("says the refusal of the password while it asks again", async () => {
      const said = state({ from_internet: true, code_set: true });
      vi.spyOn(api, "signIn").mockRejectedValue(
        new ApiError(
          403,
          "From the Internet, you can sign in to Meepearl only with an access key. Use one, or sign in from the local network.",
          "passkeys_only",
        ),
      );
      renderGate();
      await screen.findByRole("heading", { name: "Sign in to Meepearl" });
      // Still the stale answer: the form is there when it is said.
      said.mockReturnValue(new Promise(() => {}));
      type("Password", "correct horse battery");
      type("One-time code", "287082");
      fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
      expect(await screen.findByRole("alert")).toHaveTextContent(
        "From the Internet, you can sign in to Meepearl only with an access key. Use one",
      );
    });

    describe("from the Internet, with a key kept and no one-time code", () => {
      const noCode = (more: object = {}) =>
        state({ from_internet: true, code_set: false, ...more });
      const SAID =
        "From the Internet, the password also needs a one-time code, and none is set up: sign in with an access key, or from the local network.";

      it("heads the normal sign-in, puts the key first, and says why the password cannot serve", async () => {
        noCode();
        renderGate();
        const button = await shown();
        expect(
          screen.getByRole("heading", { name: "Sign in to Meepearl" }),
        ).toBeInTheDocument();
        expect(
          screen.queryByRole("heading", {
            name: "Signing in from the Internet is not set up",
          }),
        ).toBeNull();
        expect(
          screen.queryByText(/Sign in from the local network and set it up/),
        ).toBeNull();
        const said = screen.getByText(SAID);
        expect(
          button.compareDocumentPosition(said) &
            Node.DOCUMENT_POSITION_FOLLOWING,
        ).toBeTruthy();
        expect(screen.getByRole("button", { name: "Try again" })).toBeVisible();
      });

      it("asks again where it stands with the button that is kept", async () => {
        const asked = noCode();
        renderGate();
        await shown();
        const before = asked.mock.calls.length;
        fireEvent.click(screen.getByRole("button", { name: "Try again" }));
        await waitFor(() =>
          expect(asked.mock.calls.length).toBeGreaterThan(before),
        );
      });

      it("is as it was where no key button is shown", async () => {
        noCode({ passkeys_set: false });
        renderGate();
        expect(
          await screen.findByRole("heading", {
            name: "Signing in from the Internet is not set up",
          }),
        ).toBeInTheDocument();
        expect(screen.queryByText(SAID)).toBeNull();
        expect(screen.queryByRole("button", { name: BUTTON })).toBeNull();
      });

      it("does not send, after a key that was refused, to a password that cannot serve", async () => {
        deviceCan(vi.fn().mockResolvedValue(signed()));
        vi.spyOn(api, "finishKeySignIn").mockRejectedValue(
          new ApiError(
            401,
            "This access key was not accepted.",
            "passkey_refused",
          ),
        );
        noCode();
        renderGate();
        await shown();
        click();
        const alert = await screen.findByRole("alert");
        expect(alert).toHaveTextContent(
          "This access key was not accepted. If this device holds no access key for this Meepearl, use another device, or sign in from the local network.",
        );
        expect(alert).not.toHaveTextContent("use the password");
      });
    });

    describe("where focus lands", () => {
      it("does not put it in the password field when a key button is shown above", async () => {
        state();
        renderGate();
        await shown();
        expect(document.activeElement).not.toBe(
          screen.getByLabelText("Password"),
        );
      });

      it("puts it in the password field when there is no key button", async () => {
        state({ passkeys_set: false });
        renderGate();
        await screen.findByRole("heading", { name: "Sign in to Meepearl" });
        expect(document.activeElement).toBe(screen.getByLabelText("Password"));
      });
    });

    describe("focus when one sign-in screen replaces another", () => {
      const keysOnly = {
        from_internet: true,
        code_set: true,
        password_here: false,
      };
      const noCode = { from_internet: true, code_set: false };
      const again = () => {
        const button = screen.getByRole("button", { name: "Try again" });
        // As a press gives it focus: it goes with the screen.
        button.focus();
        fireEvent.click(button);
      };
      const heading = () =>
        screen.getByRole("heading", { name: "Sign in to Meepearl", level: 1 });

      it("puts focus on the heading of the form with a key button that replaces the keys-only screen", async () => {
        const said = state(keysOnly);
        renderGate();
        await shown();
        said.mockResolvedValue({
          password_set: true,
          signed_in: false,
          passkeys_set: true,
          passkeys_here: true,
          password_here: true,
        });
        again();
        await screen.findByLabelText("Password");
        await waitFor(() => expect(document.activeElement).toBe(heading()));
        expect(heading()).toHaveAttribute("tabindex", "-1");
      });

      it("puts focus on the heading when the no-code screen gains a key button", async () => {
        // The button pressed goes with the plain screen: another stands
        // in its place, under the key.
        const said = state({ ...noCode, passkeys_set: false });
        renderGate();
        await screen.findByRole("heading", {
          name: "Signing in from the Internet is not set up",
        });
        said.mockResolvedValue({
          password_set: true,
          signed_in: false,
          passkeys_set: true,
          passkeys_here: true,
          ...noCode,
        });
        again();
        await screen.findByRole("button", {
          name: "Use an access key",
        });
        await waitFor(() => expect(document.activeElement).toBe(heading()));
      });

      it("puts focus on the heading when the no-code screen loses its key button", async () => {
        const said = state(noCode);
        renderGate();
        await shown();
        said.mockResolvedValue({
          password_set: true,
          signed_in: false,
          passkeys_set: false,
          passkeys_here: true,
          ...noCode,
        });
        again();
        const plain = await screen.findByRole("heading", {
          name: "Signing in from the Internet is not set up",
        });
        await waitFor(() => expect(document.activeElement).toBe(plain));
      });

      it("puts focus on the heading when the form loses its key button", async () => {
        const said = state({});
        renderGate();
        const key = await screen.findByRole("button", {
          name: "Use an access key",
        });
        // As a press that came to nothing left it: it goes with the key.
        key.focus();
        said.mockResolvedValue({
          password_set: true,
          signed_in: false,
          passkeys_set: false,
          passkeys_here: true,
        });
        const fetched = globalThis.fetch;
        globalThis.fetch = vi.fn().mockResolvedValue(
          new Response(
            JSON.stringify({
              code: "login_required",
              description: "Sign in.",
            }),
            { status: 401 },
          ),
        );
        try {
          await api.printStatus().catch(() => {});
          await waitFor(() =>
            expect(
              screen.queryByRole("button", {
                name: "Use an access key",
              }),
            ).toBeNull(),
          );
          await waitFor(() => expect(document.activeElement).toBe(heading()));
        } finally {
          globalThis.fetch = fetched;
        }
      });

      it("puts focus on the heading of the form with a key button that replaces the no-code screen", async () => {
        const said = state(noCode);
        renderGate();
        await shown();
        said.mockResolvedValue({
          password_set: true,
          signed_in: false,
          passkeys_set: true,
          passkeys_here: true,
          password_here: true,
        });
        again();
        await screen.findByLabelText("Password");
        await waitFor(() => expect(document.activeElement).toBe(heading()));
      });

      it("leaves focus to the password field where the form has no key button", async () => {
        const said = state(keysOnly);
        renderGate();
        await shown();
        said.mockResolvedValue({
          password_set: true,
          signed_in: false,
          passkeys_set: false,
          password_here: true,
        });
        again();
        const field = await screen.findByLabelText("Password");
        await waitFor(() => expect(document.activeElement).toBe(field));
      });

      it.each([
        ["keys-only", keysOnly],
        ["no-code, with a key button", noCode],
        ["ordinary, with a key button", {}],
      ])(
        "takes no focus when the page opens on the %s screen",
        async (_n, more) => {
          state(more);
          renderGate();
          await shown();
          expect(document.activeElement).toBe(document.body);
        },
      );

      it("opens the page, and puts focus in it, when the password then signs in", async () => {
        const said = state(keysOnly);
        vi.spyOn(api, "signIn").mockResolvedValue({ passwords: 0, codes: 0 });
        renderGate();
        await shown();
        said.mockResolvedValue({
          password_set: true,
          signed_in: false,
          passkeys_set: true,
          passkeys_here: true,
          password_here: true,
        });
        again();
        await screen.findByLabelText("Password");
        said.mockResolvedValue({ password_set: true, signed_in: true });
        type("Password", "correct horse battery");
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
        await screen.findByText("the printer's page");
        await waitFor(() =>
          expect(document.activeElement).toBe(
            document.getElementById("content"),
          ),
        );
      });

      // Focus on something the screen change does not remove (here the
      // appearance button), so that only the guards that move it
      // unconditionally show.
      const away = () => {
        const button = screen.getByRole("button", { name: "Appearance" });
        button.focus();
        return button;
      };
      // Another tab of the browser changed what the page allows.
      const changedElsewhere = () => {
        away();
        act(() => {
          window.dispatchEvent(
            new StorageEvent("storage", {
              key: "meepearl-page-key",
              newValue: "another-tab",
            }),
          );
        });
      };

      it("puts focus on the heading of the keys-only screen that replaces the form, even from another control", async () => {
        const said = state({});
        renderGate();
        await shown();
        said.mockResolvedValue({
          password_set: true,
          signed_in: false,
          passkeys_set: true,
          passkeys_here: true,
          from_internet: true,
          code_set: true,
          password_here: false,
        });
        changedElsewhere();
        await waitFor(() =>
          expect(screen.queryByLabelText("Password")).toBeNull(),
        );
        await waitFor(() => expect(document.activeElement).toBe(heading()));
      });

      it("does the same for a form that was shown after the page opened on the keys-only screen", async () => {
        const said = state(keysOnly);
        renderGate();
        await shown();
        said.mockResolvedValue({
          password_set: true,
          signed_in: false,
          passkeys_set: true,
          passkeys_here: true,
          password_here: true,
        });
        again();
        await screen.findByLabelText("Password");
        said.mockResolvedValue({
          password_set: true,
          signed_in: false,
          passkeys_set: true,
          passkeys_here: true,
          ...keysOnly,
        });
        changedElsewhere();
        await waitFor(() =>
          expect(screen.queryByLabelText("Password")).toBeNull(),
        );
        await waitFor(() => expect(document.activeElement).toBe(heading()));
      });

      it("puts focus in the page that replaces the form, even from a control outside the gate", async () => {
        // The one case where what had focus survives the form: it is
        // not under the gate (the form's own controls and the gate's
        // header go with it, and focus is then nowhere).
        const outside = document.createElement("button");
        document.body.append(outside);
        try {
          const said = state({});
          renderGate();
          await shown();
          outside.focus();
          said.mockResolvedValue({ password_set: true, signed_in: true });
          act(() => {
            window.dispatchEvent(
              new StorageEvent("storage", {
                key: "meepearl-page-key",
                newValue: "another-tab",
              }),
            );
          });
          await screen.findByText("the printer's page");
          await waitFor(() =>
            expect(document.activeElement).toBe(
              document.getElementById("content"),
            ),
          );
        } finally {
          outside.remove();
        }
      });
    });

    describe("what Try again says it tries", () => {
      const WHAT =
        "Back on the local network? Ask Meepearl again where this page is opened from.";
      const SAME =
        "Nothing has changed: this page is still opened from the Internet.";
      const keysOnly = {
        from_internet: true,
        code_set: true,
        password_here: false,
      };
      const noCode = { from_internet: true, code_set: false };
      const again = () => screen.getByRole("button", { name: "Try again" });
      const live = () =>
        again().parentElement!.querySelector<HTMLElement>("[aria-live]")!;

      it.each([
        ["keys-only", keysOnly],
        ["no-code, with a key button", noCode],
      ])(
        "ties the sentence to the button on the %s screen",
        async (_n, more) => {
          state(more);
          renderGate();
          await shown();
          const what = screen.getByText(WHAT);
          expect(again()).toHaveAttribute("aria-describedby", what.id);
          expect(what.id).not.toBe("");
          expect(
            what.compareDocumentPosition(again()) &
              Node.DOCUMENT_POSITION_FOLLOWING,
          ).toBeTruthy();
          // Present and empty beforehand.
          expect(live()).toHaveAttribute("aria-live", "polite");
          expect(live()).toBeEmptyDOMElement();
          expect(again()).toHaveTextContent("Try again");
        },
      );

      it("says nothing of it on the no-code screen without a key button", async () => {
        state({ ...noCode, passkeys_set: false });
        renderGate();
        await screen.findByRole("heading", {
          name: "Signing in from the Internet is not set up",
        });
        expect(screen.queryByText(WHAT)).toBeNull();
        expect(again()).not.toHaveAttribute("aria-describedby");
      });

      it("ties the sentence to the button on the not-set-up screen", async () => {
        state({ password_set: false, from_internet: true, code_set: false });
        renderGate();
        await screen.findByRole("heading", {
          name: "Meepearl is not set up yet",
        });
        expect(again()).toHaveAccessibleDescription(WHAT);
      });

      describe("on the no-code screen without a key button", () => {
        const bare = { ...noCode, passkeys_set: false };
        const heading = () =>
          screen.findByRole("heading", {
            name: "Signing in from the Internet is not set up",
          });

        it("says that nothing has changed", async () => {
          const said = state(bare);
          renderGate();
          await heading();
          const before = said.mock.calls.length;
          fireEvent.click(again());
          await waitFor(() =>
            expect(said.mock.calls.length).toBeGreaterThan(before),
          );
          await waitFor(() => expect(live()).toHaveTextContent(SAME));
        });

        it("says that Meepearl could not be reached", async () => {
          const said = state(bare);
          renderGate();
          await heading();
          expect(live()).toBeEmptyDOMElement();
          said.mockRejectedValue(new ApiError(0, "down", "network"));
          fireEvent.click(again());
          await waitFor(() =>
            expect(live()).toHaveTextContent(
              "Meepearl could not be reached. Try again in a moment.",
            ),
          );
        });
      });

      it.each([
        ["keys-only", keysOnly],
        ["no-code, with a key button", noCode],
      ])("says that nothing has changed on the %s screen", async (_n, more) => {
        const said = state(more);
        renderGate();
        await shown();
        const before = said.mock.calls.length;
        fireEvent.click(again());
        await waitFor(() =>
          expect(said.mock.calls.length).toBeGreaterThan(before),
        );
        await waitFor(() => expect(live()).toHaveTextContent(SAME));
      });

      it("empties it when the button is pressed again", async () => {
        const said = state(keysOnly);
        renderGate();
        await shown();
        fireEvent.click(again());
        await waitFor(() => expect(live()).toHaveTextContent(SAME));
        said.mockReturnValue(new Promise(() => {}));
        fireEvent.click(again());
        await waitFor(() => expect(live()).toBeEmptyDOMElement());
      });

      it("says nothing of it when the answer brings another screen", async () => {
        const said = state(keysOnly);
        renderGate();
        await shown();
        said.mockResolvedValue({
          password_set: true,
          signed_in: false,
          passkeys_set: true,
          passkeys_here: true,
          password_here: true,
        });
        fireEvent.click(again());
        await screen.findByLabelText("Password");
        expect(screen.queryByText(SAME)).toBeNull();
      });

      it("says so when Meepearl could not be asked", async () => {
        // What was there stays shown when asking again fails: without a
        // word, the press would seem to have done nothing.
        const said = state(keysOnly);
        renderGate();
        await shown();
        said.mockRejectedValue(new ApiError(0, "down", "network"));
        fireEvent.click(again());
        await waitFor(() =>
          expect(live()).toHaveTextContent(
            "Meepearl could not be reached. Try again in a moment.",
          ),
        );
        expect(screen.queryByText(SAME)).toBeNull();
        // And asked again, once it answers, it says what it then finds.
        said.mockResolvedValue({
          password_set: true,
          signed_in: false,
          passkeys_set: true,
          passkeys_here: true,
          ...keysOnly,
        });
        fireEvent.click(again());
        await waitFor(() => expect(live()).toHaveTextContent(SAME));
      });

      // Another request of the page is told that nobody is signed in: the
      // page then asks where it stands by itself, with nothing pressed.
      const askedByItself = async () => {
        const fetched = globalThis.fetch;
        globalThis.fetch = vi.fn().mockResolvedValue(
          new Response(
            JSON.stringify({
              code: "login_required",
              description: "Sign in.",
            }),
            { status: 401 },
          ),
        );
        try {
          await api.printStatus().catch(() => {});
        } finally {
          globalThis.fetch = fetched;
        }
      };

      it("no longer says that Meepearl could not be reached once it has answered", async () => {
        const said = state(keysOnly);
        renderGate();
        await shown();
        said.mockRejectedValue(new ApiError(0, "down", "network"));
        fireEvent.click(again());
        await waitFor(() =>
          expect(live()).toHaveTextContent("Meepearl could not be reached."),
        );
        // It answers again, asked by the page itself: the sentence would
        // no longer be true.
        said.mockResolvedValue({
          password_set: true,
          signed_in: false,
          passkeys_set: true,
          passkeys_here: true,
          ...keysOnly,
        });
        const before = said.mock.calls.length;
        await askedByItself();
        await waitFor(() =>
          expect(said.mock.calls.length).toBeGreaterThan(before),
        );
        await waitFor(() => expect(live()).toBeEmptyDOMElement());
      });

      it("says nothing when Meepearl cannot be asked and nothing was pressed", async () => {
        const said = state(keysOnly);
        renderGate();
        await shown();
        said.mockRejectedValue(new ApiError(0, "down", "network"));
        const before = said.mock.calls.length;
        await askedByItself();
        await waitFor(() =>
          expect(said.mock.calls.length).toBeGreaterThan(before),
        );
        await new Promise((r) => setTimeout(r, 50));
        expect(live()).toBeEmptyDOMElement();
      });

      it("does not say that nothing has changed when the screen it stays on has", async () => {
        // No key could be used; one can now: the button for it appears,
        // on the same screen.
        const said = state({ ...keysOnly, passkeys_set: false });
        renderGate();
        await screen.findByText(/No access key can be used now/);
        said.mockResolvedValue({
          password_set: true,
          signed_in: false,
          passkeys_set: true,
          passkeys_here: true,
          ...keysOnly,
        });
        fireEvent.click(again());
        await screen.findByRole("button", {
          name: "Use an access key",
        });
        await new Promise((r) => setTimeout(r, 50));
        expect(live()).toBeEmptyDOMElement();
      });

      it("says nothing when Meepearl answers without having been asked from here", async () => {
        const said = state(keysOnly);
        renderGate();
        await shown();
        const before = said.mock.calls.length;
        await askedByItself();
        await waitFor(() =>
          expect(said.mock.calls.length).toBeGreaterThan(before),
        );
        await new Promise((r) => setTimeout(r, 50));
        expect(live()).toBeEmptyDOMElement();
      });

      it("keeps saying that nothing has changed when Meepearl answers without having been asked from here", async () => {
        const said = state(keysOnly);
        renderGate();
        await shown();
        fireEvent.click(again());
        await waitFor(() => expect(live()).toHaveTextContent(SAME));
        // The page asks again by itself, and gets the same answer: what
        // the press found is no less true.
        const before = said.mock.calls.length;
        await askedByItself();
        await waitFor(() =>
          expect(said.mock.calls.length).toBeGreaterThan(before),
        );
        await new Promise((r) => setTimeout(r, 50));
        expect(live()).toHaveTextContent(SAME);
      });

      it("drops 'nothing has changed' when the screen changes later, by itself", async () => {
        const said = state({ ...keysOnly, passkeys_set: false });
        renderGate();
        await screen.findByText(/No access key can be used now/);
        fireEvent.click(again());
        await waitFor(() => expect(live()).toHaveTextContent(SAME));
        // Later, asked by something else, Meepearl answers otherwise: the
        // screen is another, and the sentence was about the one before.
        said.mockResolvedValue({
          password_set: true,
          signed_in: false,
          passkeys_set: true,
          passkeys_here: true,
          ...keysOnly,
        });
        await askedByItself();
        await screen.findByRole("button", {
          name: "Use an access key",
        });
        expect(live()).toBeEmptyDOMElement();
      });

      it("is said in French", async () => {
        vi.spyOn(navigator, "languages", "get").mockReturnValue(["fr-FR"]);
        state(keysOnly);
        renderGate();
        await screen.findByText(
          /Redemandez à Meepearl d'où cette page est ouverte\./,
        );
        fireEvent.click(screen.getByRole("button", { name: "Réessayer" }));
        await screen.findByText(
          /cette page est toujours ouverte depuis Internet\./,
        );
      });
    });

    describe("one alert at a time, when the form refuses by itself", () => {
      it("clears the key's alert when Sign in is pressed with no password", async () => {
        deviceCan(
          vi.fn().mockRejectedValue(new DOMException("x", "NotAllowedError")),
        );
        state();
        renderGate();
        await shown();
        click();
        await screen.findByRole("alert");
        expect(document.getElementById("key-sign-in-error")).not.toBeNull();
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
        await waitFor(() =>
          expect(document.getElementById("key-sign-in-error")).toBeNull(),
        );
        expect(screen.getAllByRole("alert")).toHaveLength(1);
      });
    });

    describe("a stale answer after a sign-out", () => {
      it("does not overwrite the state of a page signed in again", async () => {
        let answer: (state: object) => void = () => {};
        const said = vi
          .spyOn(api, "authState")
          .mockResolvedValue({ password_set: true, signed_in: true });
        vi.spyOn(api, "signOut").mockResolvedValue();
        vi.spyOn(api, "signIn").mockResolvedValue({ passwords: 0, codes: 0 });
        let leave: () => Promise<void> = async () => {};
        function Leave() {
          leave = useAccess().signOut;
          return null;
        }
        function Probe() {
          const { passwordHere, fromInternet } = useAccess();
          return (
            <p>{`password here: ${passwordHere}, from the Internet: ${fromInternet}`}</p>
          );
        }
        render(
          <QueryClientProvider
            client={
              new QueryClient({
                defaultOptions: { queries: { retry: false } },
              })
            }
          >
            <LanguageProvider>
              <AccessProvider>
                <Leave />
                <Gate>
                  <p>the printer's page</p>
                  <Probe />
                </Gate>
              </AccessProvider>
            </LanguageProvider>
          </QueryClientProvider>,
        );
        await screen.findByText("the printer's page");
        // The answer to the question asked at sign-out comes late.
        said.mockImplementation(
          () =>
            new Promise((resolve) => {
              answer = resolve as (state: object) => void;
            }),
        );
        await act(() => leave());
        await screen.findByLabelText("Password");
        type("Password", "correct horse battery");
        said.mockResolvedValue({ password_set: true, signed_in: true });
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
        await screen.findByText("the printer's page");
        // Now it comes, saying that the page is not signed in.
        await act(async () => {
          answer({
            password_set: true,
            signed_in: false,
            from_internet: true,
            code_set: true,
            password_here: false,
          });
        });
        // (The query client tells its observers a moment later.)
        await act(() => new Promise((r) => setTimeout(r, 30)));
        expect(screen.getByText("the printer's page")).toBeInTheDocument();
        expect(screen.queryByLabelText("Password")).toBeNull();
        // Nothing of the stale answer was taken.
        expect(
          screen.getByText("password here: true, from the Internet: false"),
        ).toBeInTheDocument();
      });
    });

    describe("where only keys are taken", () => {
      const only = (more: object = {}) =>
        state({
          from_internet: true,
          code_set: true,
          password_here: false,
          ...more,
        });

      it("always has the button to ask again, which asks where the page stands", async () => {
        const asked = only();
        renderGate();
        await shown();
        const before = asked.mock.calls.length;
        fireEvent.click(screen.getByRole("button", { name: "Try again" }));
        await waitFor(() =>
          expect(asked.mock.calls.length).toBeGreaterThan(before),
        );
      });

      it("has it where no button can be shown too", async () => {
        only({ passkeys_set: false });
        renderGate();
        expect(
          await screen.findByRole("button", { name: "Try again" }),
        ).toBeInTheDocument();
      });

      it("says to sign in from the local network where no key is kept", async () => {
        only({ passkeys_set: false });
        renderGate();
        expect(
          await screen.findByText(
            "No access key can be used now: sign in from the local network.",
          ),
        ).toBeInTheDocument();
        expect(
          screen.queryByText(/Open Meepearl at its public name/),
        ).toBeNull();
        expect(screen.queryByRole("button", { name: BUTTON })).toBeNull();
      });

      it("says only that no key can be used where none is kept, whatever the name", async () => {
        only({ passkeys_set: false, passkeys_here: false });
        renderGate();
        await screen.findByText(
          "No access key can be used now: sign in from the local network.",
        );
        expect(
          screen.queryByText(/Open Meepearl at its public name/),
        ).toBeNull();
        expect(screen.queryByText(/This browser cannot use/)).toBeNull();
      });

      it("adds the local network where the page is not at the public name", async () => {
        only({ passkeys_here: false });
        renderGate();
        expect(
          await screen.findByText(
            "Open Meepearl at its public name to sign in with an access key, or sign in from the local network.",
          ),
        ).toBeInTheDocument();
      });

      it("says it in French", async () => {
        vi.spyOn(navigator, "languages", "get").mockReturnValue(["fr-FR"]);
        only({ passkeys_set: false });
        renderGate();
        // (The narrow space before the colon is not compared.)
        expect(
          await screen.findByText(
            "Aucune clé d'accès n'est utilisable pour l'instant : connectez-vous depuis le réseau local.",
          ),
        ).toBeInTheDocument();
      });

      it("puts focus on its heading when it replaces the form the reader was on", async () => {
        const said = state({ from_internet: true, code_set: true });
        vi.spyOn(api, "signIn").mockRejectedValue(
          new ApiError(
            403,
            "From the Internet, you can sign in to Meepearl only with an access key. Use one, or sign in from the local network.",
            "passkeys_only",
          ),
        );
        renderGate();
        await screen.findByRole("heading", { name: "Sign in to Meepearl" });
        said.mockResolvedValue({
          password_set: true,
          signed_in: false,
          from_internet: true,
          code_set: true,
          passkeys_set: true,
          passkeys_here: true,
          password_here: false,
        });
        type("Password", "correct horse battery");
        type("One-time code", "287082");
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
        await waitFor(() =>
          expect(screen.queryByLabelText("Password")).toBeNull(),
        );
        const heading = screen.getByRole("heading", {
          name: "Sign in to Meepearl",
          level: 1,
        });
        await waitFor(() => expect(document.activeElement).toBe(heading));
        expect(heading).toHaveAttribute("tabindex", "-1");
      });

      it("does not take focus when the page opens on it", async () => {
        only();
        renderGate();
        const heading = await screen.findByRole("heading", {
          name: "Sign in to Meepearl",
        });
        await shown();
        expect(document.activeElement).not.toBe(heading);
      });
    });

    it("asks again where it stands after signing out, so that a page signed in outside and out at home gets the form", async () => {
      const said = vi.spyOn(api, "authState").mockResolvedValue({
        password_set: true,
        signed_in: true,
        from_internet: true,
        code_set: true,
        passkeys_set: true,
        passkeys_here: true,
        password_here: false,
      });
      vi.spyOn(api, "signOut").mockResolvedValue();
      let leave: () => Promise<void> = async () => {};
      function Leave() {
        leave = useAccess().signOut;
        return null;
      }
      render(
        <QueryClientProvider
          client={
            new QueryClient({ defaultOptions: { queries: { retry: false } } })
          }
        >
          <LanguageProvider>
            <AccessProvider>
              <Leave />
              <Gate>
                <p>the printer's page</p>
              </Gate>
            </AccessProvider>
          </LanguageProvider>
        </QueryClientProvider>,
      );
      await screen.findByText("the printer's page");
      // Back home by the time it signs out.
      said.mockResolvedValue({
        password_set: true,
        signed_in: false,
        from_internet: false,
        passkeys_set: true,
        passkeys_here: false,
        password_here: true,
      });
      await act(() => leave());
      expect(await screen.findByLabelText("Password")).toBeInTheDocument();
      expect(screen.queryByText(/with an access key\./)).toBeNull();
    });

    describe("what the throttles of the key flow say", () => {
      const refusing = (error: ApiError) => {
        deviceCan(vi.fn().mockResolvedValue(signed()));
        vi.spyOn(api, "finishKeySignIn").mockRejectedValue(error);
        state();
        renderGate();
      };

      it("says attempts, not passwords, with the wait", async () => {
        refusing(
          new ApiError(
            429,
            "Too many failed attempts. Try again in 5 seconds.",
            "too_many_attempts",
          ),
        );
        await shown();
        click();
        const alert = await screen.findByRole("alert");
        expect(alert).toHaveTextContent("Too many attempts. Try again in 5 s.");
        expect(alert).not.toHaveTextContent("passwords");
      });

      it("says it without a number where the wait is not known", async () => {
        refusing(new ApiError(429, "Slow down.", "too_many_attempts"));
        await shown();
        click();
        expect(await screen.findByRole("alert")).toHaveTextContent(
          "Too many attempts. Try again in a moment.",
        );
      });

      it("says that signing in from the Internet is closed", async () => {
        refusing(
          new ApiError(
            429,
            "Too many sign-in attempts failed from the Internet. Signing in from there is closed for 58 minutes.",
            "sign_in_closed",
          ),
        );
        await shown();
        click();
        expect(await screen.findByRole("alert")).toHaveTextContent(
          "Too many failed sign-ins from the Internet: signing in from there is closed for now. Try again later, or sign in from the local network.",
        );
      });

      it("says them in French", async () => {
        vi.spyOn(navigator, "languages", "get").mockReturnValue(["fr-FR"]);
        refusing(
          new ApiError(
            429,
            "Too many failed attempts. Try again in 5 seconds.",
            "too_many_attempts",
          ),
        );
        fireEvent.click(
          await screen.findByRole("button", {
            name: "Utiliser une clé d'accès",
          }),
        );
        expect(await screen.findByRole("alert")).toHaveTextContent(
          "Trop de tentatives. Réessayez dans 5 s.",
        );
      });
    });

    describe("one alert at a time on the card", () => {
      it("clears the password's error when a key sign-in starts", async () => {
        vi.spyOn(api, "signIn").mockRejectedValue(
          new ApiError(401, "This is not the password.", "wrong_password"),
        );
        deviceCan(vi.fn().mockReturnValue(new Promise(() => {})));
        state();
        renderGate();
        await shown();
        type("Password", "correct horse battery");
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
        await screen.findByRole("alert");
        click();
        await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
      });

      it("clears the key's error when a password sign-in starts", async () => {
        deviceCan(
          vi.fn().mockRejectedValue(new DOMException("x", "NotAllowedError")),
        );
        vi.spyOn(api, "signIn").mockReturnValue(new Promise(() => {}));
        state();
        renderGate();
        await shown();
        click();
        await screen.findByRole("alert");
        type("Password", "correct horse battery");
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
        await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
      });
    });

    describe("a key sign-in still pending when the page goes", () => {
      it("gives the device a signal, and aborts it when the button goes", async () => {
        const get = vi.fn().mockReturnValue(new Promise(() => {}));
        deviceCan(get);
        state();
        const { unmount } = renderGate();
        await shown();
        click();
        await waitFor(() => expect(get).toHaveBeenCalledTimes(1));
        const { signal } = get.mock.calls[0][0];
        expect(signal).toBeInstanceOf(AbortSignal);
        expect(signal.aborted).toBe(false);
        unmount();
        expect(signal.aborted).toBe(true);
      });

      it("sets nothing and shows nothing when the device then says it was aborted", async () => {
        let fail: (reason: unknown) => void = () => {};
        const get = vi.fn().mockReturnValue(
          new Promise((_resolve, reject) => {
            fail = reject;
          }),
        );
        deviceCan(get);
        const finish = vi.spyOn(api, "finishKeySignIn");
        const errors = vi.spyOn(console, "error").mockImplementation(() => {});
        state();
        const { unmount, container } = renderGate();
        await shown();
        click();
        await waitFor(() => expect(get).toHaveBeenCalledTimes(1));
        unmount();
        await act(async () => {
          fail(new DOMException("aborted", "AbortError"));
        });
        expect(container).toBeEmptyDOMElement();
        expect(finish).not.toHaveBeenCalled();
        expect(errors).not.toHaveBeenCalled();
      });
    });
  });
});
