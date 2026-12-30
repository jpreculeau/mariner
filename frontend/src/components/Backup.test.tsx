import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { toast } from "@/components/ui/sonner";
import { AccessContext, type AccessState } from "@/lib/access";
import { api, ApiError, type Restored, type SettingsResponse } from "@/lib/api";
import { I18nContext, i18nFor, type Lang } from "@/lib/i18n/core";
import { saveAs } from "@/lib/save";
import Settings from "@/pages/Settings";

vi.mock("@/components/ui/sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));
vi.mock("@/lib/save", () => ({ saveAs: vi.fn() }));

const kept: SettingsResponse = {
  settings: {
    printer_display_name: "Saturn",
    uvtools_enabled: true,
    sdcp_enabled: true,
    assume_printer_off: false,
    adhesion_check: false,
    printer_profile: null,
  },
  restart_needed: false,
  can_restart: true,
  ask_which_printer: false,
};
const madeAt = new Date(2026, 11, 24, 18, 30).getTime() / 1000;
const held = JSON.stringify({
  meepearl_backup: 1,
  made_at: madeAt,
  version: "1.0",
  parts: {},
});

/** With the settings around it: they wait for Meepearl to be back. */
async function draw({ fromInternet = false, lang = "en" as Lang } = {}) {
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <I18nContext.Provider value={i18nFor(lang, () => {})}>
        <AccessContext.Provider
          value={{ fromInternet, hostCommands: true } as AccessState}
        >
          <MemoryRouter initialEntries={["/settings/computer"]}>
            <Routes>
              <Route path="/settings/:tab?" element={<Settings />} />
            </Routes>
          </MemoryRouter>
        </AccessContext.Provider>
      </I18nContext.Provider>
    </QueryClientProvider>,
  );
  await screen.findByRole("heading", { level: 1 });
  await screen.findAllByRole("tab");
}

const press = (name: string) =>
  fireEvent.click(screen.getByRole("button", { name }));
const pick = (content: string) =>
  fireEvent.change(screen.getByTestId("backup-file"), {
    target: { files: [new File([content], "meepearl.json")] },
  });

describe("the backup of the settings", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.mocked(saveAs).mockClear();
    vi.mocked(toast.success).mockClear();
    vi.mocked(toast.error).mockClear();
    vi.spyOn(api, "settings").mockResolvedValue(kept);
    vi.spyOn(api, "updates").mockRejectedValue(new Error("unread"));
    vi.spyOn(api, "upkeep").mockRejectedValue(new Error("unread"));
    vi.spyOn(api, "diagnostics").mockResolvedValue({
      meepearl: null,
      computer: null,
      printer: null,
      room: { files: null, spool: null },
      exchanges: [],
      problems: [],
      problems_since_start: 0,
    });
    vi.spyOn(api, "profiles").mockResolvedValue({ profiles: [], added: [] });
  });

  it("is saved in a file that says its day, and what is not in it", async () => {
    const content = new Blob([held]);
    vi.spyOn(api, "backup").mockResolvedValue(content);
    await draw();
    expect(
      screen.getByRole("button", { name: "Save the settings" }),
    ).toHaveAccessibleDescription(/^Not in the file: passwords, tokens/);
    press("Save the settings");
    await waitFor(() => expect(saveAs).toHaveBeenCalledTimes(1));
    expect(vi.mocked(saveAs).mock.calls[0][0]).toBe(content);
    expect(vi.mocked(saveAs).mock.calls[0][1]).toMatch(
      /^meepearl-\d{4}-\d\d-\d\d\.json$/,
    );
  });

  it("says why it was not saved", async () => {
    vi.spyOn(api, "backup").mockRejectedValue(
      new ApiError(403, "From the local network alone.", "local_network_only"),
    );
    await draw();
    press("Save the settings");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "From the local network alone.",
    );
    expect(saveAs).not.toHaveBeenCalled();
  });

  it("is not offered from the Internet", async () => {
    await draw({ fromInternet: true });
    expect(
      screen.getByText(/^The settings are saved and put back from the local/),
    ).toBeVisible();
    expect(screen.queryByTestId("backup-file")).toBeNull();
  });

  it.each([
    ["no JSON", "[general]"],
    ["nothing", "null"],
    ["other JSON", '{"made_at": 1}'],
    ["no date", '{"meepearl_backup": 1, "made_at": 1e300}'],
    ["too much", held + " ".repeat(500_000)],
  ])("says at once that a file with %s is none", async (_, content) => {
    const restore = vi.spyOn(api, "restore");
    await draw();
    pick(content);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "This file is not a backup of Meepearl. Nothing was changed.",
    );
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(restore).not.toHaveBeenCalled();
  });

  it("changes nothing before it was agreed to", async () => {
    const restore = vi.spyOn(api, "restore");
    await draw();
    pick(held);
    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveAccessibleDescription(
      /made on Dec 24, 2026, 6:30\sPM.*replaces the present settings.*save them first/,
    );
    expect(screen.getByRole("button", { name: "Cancel" })).toHaveFocus();
    press("Cancel");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(restore).not.toHaveBeenCalled();
  });

  it("cannot be called off once it is asked for", async () => {
    let answer: (given: Restored) => void = () => undefined;
    vi.spyOn(api, "restore").mockReturnValue(
      new Promise((resolve) => (answer = resolve)),
    );
    await draw();
    pick(held);
    const dialog = await screen.findByRole("dialog");
    press("Put back");
    const cancel = screen.getByRole("button", { name: "Cancel" });
    await waitFor(() =>
      expect(cancel).toHaveAttribute("aria-disabled", "true"),
    );
    press("Cancel");
    fireEvent.keyDown(dialog, { key: "Escape" });
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    answer({ to_type_again: [], restarts: false });
    await screen.findByText("The backup was put back.");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("says what to type again, where, and to restart by hand", async () => {
    const restore = vi.spyOn(api, "restore").mockResolvedValue({
      to_type_again: ["settings", "home_assistant", "mqtt", "robots"],
      restarts: false,
    });
    await draw();
    pick(held);
    await screen.findByRole("dialog");
    press("Put back");
    const done = (await screen.findByText("The backup was put back."))
      .parentElement!;
    expect(restore).toHaveBeenCalledWith(held);
    expect(done).toHaveAttribute("role", "status");
    await waitFor(() => expect(done).toHaveFocus());
    expect(done).toHaveTextContent(/Restart Meepearl the way it was started/);
    expect(
      screen.getAllByRole("listitem").map((item) => item.textContent),
    ).toEqual([
      "The password of the printer (Printer)",
      "The access token of Home Assistant, whose link is off until then (Equipment)",
      "The password for MQTT, whose link is off until then (Equipment)",
      "The key of a robot, which is not called after a print until you choose it again (Equipment)",
    ]);
    fireEvent.click(screen.getByRole("link", { name: "Printer" }));
    expect(screen.getByRole("tab", { name: "Printer" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
  });

  it("draws the tabs anew with what was put back", async () => {
    vi.spyOn(api, "restore").mockResolvedValue({
      to_type_again: [],
      restarts: false,
    });
    await draw();
    fireEvent.click(screen.getByRole("tab", { name: "Printer" }));
    fireEvent.change(
      await screen.findByLabelText("Name shown for the printer"),
      {
        target: { value: "typed, not saved" },
      },
    );
    fireEvent.click(screen.getByRole("tab", { name: "Computer" }));
    pick(held);
    await screen.findByRole("dialog");
    press("Put back");
    await screen.findByText("The backup was put back.");
    fireEvent.click(screen.getByRole("tab", { name: "Printer" }));
    await waitFor(() =>
      expect(screen.getByLabelText("Name shown for the printer")).toHaveValue(
        "Saturn",
      ),
    );
  });

  it("waits for Meepearl to be back, and keeps what is to be typed", async () => {
    vi.spyOn(api, "restore").mockResolvedValue({
      to_type_again: ["cameras"],
      restarts: true,
    });
    await draw();
    pick(held);
    await screen.findByRole("dialog");
    vi.mocked(api.settings).mockRejectedValueOnce(
      new ApiError(0, "Meepearl cannot be reached.", "network"),
    );
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      press("Put back");
      expect(await screen.findByText(/^Meepearl is restarting/)).toBeVisible();
      expect(
        screen.getByRole("button", { name: "Put back a backup" }),
      ).toHaveAttribute("aria-disabled", "true");
      expect(screen.queryByRole("link", { name: "Equipment" })).toBeNull();
      await vi.advanceTimersByTimeAsync(1600);
      expect(toast.success).not.toHaveBeenCalled();
      await vi.advanceTimersByTimeAsync(1600);
    } finally {
      vi.useRealTimers();
    }
    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith("Meepearl is back."),
    );
    expect(screen.queryByText(/^Meepearl is restarting/)).toBeNull();
    expect(screen.getByText(/^A camera to be set up again/)).toBeVisible();
    expect(screen.getByRole("link", { name: "Equipment" })).toBeVisible();
    expect(screen.queryByText(/the way it was started/)).toBeNull();
  });

  it("leaves nothing typed before, even if Meepearl is long to be back", async () => {
    vi.spyOn(api, "restore").mockResolvedValue({
      to_type_again: [],
      restarts: true,
    });
    await draw();
    fireEvent.click(screen.getByRole("tab", { name: "Printer" }));
    const typed = screen.getByLabelText("Name shown for the printer");
    fireEvent.change(typed, { target: { value: "Typed before" } });
    fireEvent.click(screen.getByRole("tab", { name: "Computer" }));
    pick(held);
    await screen.findByRole("dialog");
    vi.mocked(api.settings).mockRejectedValue(
      new ApiError(0, "Meepearl cannot be reached.", "network"),
    );
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      press("Put back");
      await screen.findByText(/^Meepearl is restarting/);
      await vi.advanceTimersByTimeAsync(90_000);
    } finally {
      vi.useRealTimers();
    }
    expect(toast.success).not.toHaveBeenCalled();
    await waitFor(() =>
      expect(screen.queryByDisplayValue("Typed before")).toBeNull(),
    );
  });

  it.each([
    [
      400,
      "backup_not_valid",
      /n'a été changé : ce fichier ne peut pas être remis/,
    ],
    [400, "backup_too_new", /Mettez d'abord celui-ci à jour/],
    [
      409,
      "restore_not_now",
      /ne peuvent être remis que quand rien ne s'imprime/,
    ],
    [403, "local_network_only", /uniquement depuis le réseau local/],
  ])(
    "says why it was refused with %i, and stays",
    async (status, code, why) => {
      const restore = vi
        .spyOn(api, "restore")
        .mockRejectedValue(new ApiError(status, "In English.", code));
      await draw({ lang: "fr" });
      pick(held);
      const dialog = await screen.findByRole("dialog");
      press("Remettre");
      const said = await screen.findByRole("alert");
      expect(said).toHaveTextContent(why);
      expect(dialog).toContainElement(said);
      expect(screen.queryByText("La sauvegarde a été remise.")).toBeNull();
      // Asked again, once what hindered is over.
      press("Remettre");
      await waitFor(() => expect(restore).toHaveBeenCalledTimes(2));
    },
  );

  it("leaves it to the page to say that the session is over", async () => {
    vi.spyOn(api, "restore").mockRejectedValue(
      new ApiError(401, "Sign in first.", "login_required"),
    );
    await draw();
    pick(held);
    await screen.findByRole("dialog");
    press("Put back");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.queryByText("Sign in first.")).toBeNull();
  });
});

describe("what is sent and received of a backup", () => {
  it("is the file as it is", async () => {
    vi.restoreAllMocks();
    const fetched = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(async () => new Response(held));
    expect(await (await api.backup()).text()).toBe(held);
    expect(fetched.mock.calls[0][0]).toBe("/api/backup");
    await api.restore(held);
    expect(fetched.mock.calls[1]).toMatchObject([
      "/api/backup",
      {
        method: "POST",
        body: held,
        headers: { "Content-Type": "application/json" },
      },
    ]);
    fetched.mockRestore();
  });
});
