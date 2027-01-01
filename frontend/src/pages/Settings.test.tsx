import { describe, it, expect, vi, beforeEach } from "vitest";
import {
  render,
  screen,
  fireEvent,
  waitFor,
  within,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import Settings from "./Settings";
import {
  api,
  ApiError,
  type Diagnostics,
  type SettingsResponse,
} from "@/lib/api";
import { AccessContext, type AccessState } from "@/lib/access";
import { toast } from "@/components/ui/sonner";

vi.mock("@/components/ui/sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));

const shown: SettingsResponse = {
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

const nothingYet: Diagnostics = {
  meepearl: null,
  computer: null,
  printer: null,
  room: { files: null, spool: null },
  exchanges: [],
  problems: [],
  problems_since_start: 0,
};

const access: AccessState = {
  access: "in",
  retry: vi.fn(),
  failure: null,
  signedOutUnasked: false,
  fromInternet: false,
  codeSet: false,
  keysSet: false,
  keysHere: false,
  passwordHere: true,
  hostCommands: true,
  signInWithKey: vi.fn(),
  choosePassword: vi.fn(),
  signIn: vi.fn(),
  signOut: vi.fn().mockResolvedValue(undefined),
};

/** The settings, on one of their tabs. */
function renderSettings(at = "printer") {
  return render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <AccessContext.Provider value={access}>
        <MemoryRouter initialEntries={[`/settings/${at}`]}>
          <Routes>
            <Route path="/settings/:tab?" element={<Settings />} />
          </Routes>
        </MemoryRouter>
      </AccessContext.Provider>
    </QueryClientProvider>,
  );
}

const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

describe("Settings", () => {
  it("has the resin stirred before each print, by the cable alone", async () => {
    const settings = { ...shown.settings, stir_before_print: 0 };
    vi.mocked(api.settings).mockResolvedValue({
      ...shown,
      settings,
      printer_link: { kind: "serial", address: "/dev/serial0" },
    });
    const change = vi
      .spyOn(api, "saveSettings")
      .mockResolvedValue({ ...shown, settings });
    renderSettings();
    fireEvent.click(await screen.findByLabelText(/^Stir the resin before/));
    expect(screen.queryByLabelText("Before each print")).toBeNull();
    await waitFor(() =>
      expect(change).toHaveBeenCalledWith({ stir_before_print: 5 }),
    );
  });

  it("has it stirred only once it has stood for long, if that is chosen", async () => {
    const settings = {
      ...shown.settings,
      stir_before_print: 5,
      stir_after_hours: 0,
    };
    const link = { kind: "serial" as const, address: "/dev/serial0" };
    vi.mocked(api.settings).mockResolvedValue({
      ...shown,
      settings,
      printer_link: link,
    });
    const change = vi.spyOn(api, "saveSettings").mockResolvedValue({
      ...shown,
      settings: { ...settings, stir_after_hours: 12 },
      printer_link: link,
    });
    renderSettings();
    expect(await screen.findByLabelText("Before each print")).toBeChecked();
    expect(screen.queryByLabelText("Stood for at least")).toBeNull();
    fireEvent.click(screen.getByLabelText(/^Only when the resin has stood/));
    const hours = await screen.findByLabelText("Stood for at least");
    expect(change).toHaveBeenCalledWith({ stir_after_hours: 12 });
    await waitFor(() =>
      expect(hours).toHaveAttribute("aria-disabled", "false"),
    );
    fireEvent.change(hours, { target: { value: "72" } });
    await waitFor(() =>
      expect(change).toHaveBeenLastCalledWith({ stir_after_hours: 72 }),
    );
  });

  it("speaks of no stirring where the printer has no cable", async () => {
    vi.mocked(api.settings).mockResolvedValue({
      ...shown,
      settings: { ...shown.settings, stir_before_print: 0 },
      printer_link: { kind: "sdcp", address: "192.168.1.20" },
    });
    renderSettings();
    expect(await screen.findByLabelText(/^Pause to check/)).toBeVisible();
    expect(screen.queryByLabelText(/^Stir the resin before/)).toBeNull();
  });

  beforeEach(() => {
    vi.restoreAllMocks();
    vi.mocked(toast.error).mockClear();
    vi.mocked(toast.success).mockClear();
    vi.mocked(access.signOut).mockReset().mockResolvedValue(undefined);
    vi.spyOn(api, "settings").mockResolvedValue(shown);
    // As for the access keys: the diagnostics part reads its own.
    vi.spyOn(api, "diagnostics").mockResolvedValue(nothingYet);
    vi.spyOn(api, "profiles").mockResolvedValue({ profiles: [], added: [] });
    vi.spyOn(api, "homeAssistant").mockResolvedValue({
      enabled: false,
      address: "",
      token_set: false,
      notify: "",
      script: "",
      sensor: "",
      heater: "",
      heater_timer: "",
      heat_on_file: false,
      heat_wait_minutes: 60,
      wait_warm: false,
      warm_from: 22,
      warm_to: 35,
      warm_minutes: 5,
      fan: "",
      fan_timer: "",
      fan_minutes: 30,
      light: "",
      light_follows: false,
      light_resin: false,
      prints_followed: true,
      last: null,
      built_in: [],
    });
    vi.spyOn(api, "resins").mockResolvedValue({ resins: [], in_vat: null });
    vi.spyOn(api, "upkeep").mockResolvedValue({ parts: [] });
    vi.spyOn(api, "cameraSettings").mockResolvedValue({ cameras: [], most: 4 });
    // The access keys part reads its own list: an answer, so that it
    // says nothing of its own to the tests of the other parts.
    vi.spyOn(api, "passkeys").mockResolvedValue({
      possible: false,
      usable_here: false,
      public_name: null,
      address: null,
      keys: [],
      only_from_internet: false,
      most: 10,
      name_at_most: 40,
    });
  });

  it("uses the model of the printer picked, and stays where it was", async () => {
    const one = {
      brand: "Maker",
      model: "One",
      resolution: "3840x2400",
      xyz_size: "192x120x200",
    };
    vi.mocked(api.profiles).mockResolvedValue({
      profiles: [one],
      added: [],
    });
    const save = vi.spyOn(api, "saveSettings").mockResolvedValue({
      ...shown,
      settings: { ...shown.settings, printer_profile: { ...one } },
    });
    const refresh = vi.spyOn(QueryClient.prototype, "invalidateQueries");
    renderSettings();
    fireEvent.change(await screen.findByLabelText("Model"), {
      target: { value: "0" },
    });
    const use = screen.getByRole("button", { name: "Use this model" });
    use.focus();
    fireEvent.click(use);

    await waitFor(() =>
      expect(save).toHaveBeenCalledWith({ printer_profile: one }),
    );
    // In use: it can be exported, and there is nothing left to do.
    // By its words: looked for by role again and again, it takes seconds here.
    expect(await screen.findByText("Export this profile")).toBeInTheDocument();
    expect(use).toHaveAttribute("aria-disabled", "true");
    expect(use).toHaveFocus();
    // What was said of the files was for another printer.
    expect(refresh).toHaveBeenCalledWith({ queryKey: ["fileDetails"] });
  });

  it("has a part for the access keys", async () => {
    vi.spyOn(api, "passkeys").mockResolvedValue({
      possible: true,
      usable_here: false,
      public_name: "meepearl.example",
      address: "https://meepearl.example",
      keys: [],
      only_from_internet: false,
      most: 10,
      name_at_most: 40,
    });
    renderSettings("access");
    expect(await screen.findByText("No access key yet.")).toBeInTheDocument();
  });

  it("is led to the diagnostics by a link", async () => {
    const scroll = vi.fn();
    Element.prototype.scrollIntoView = scroll;
    renderSettings("computer#diagnostics");
    const title = await screen.findByRole("heading", { name: "Diagnostics" });
    await waitFor(() => expect(scroll).toHaveBeenCalled());
    expect(scroll.mock.contexts[0]).toBe(
      document.getElementById("diagnostics"),
    );
    // And a keyboard goes on from there.
    expect(title).toHaveFocus();
  });

  it("finds them where they were before there were tabs", async () => {
    renderSettings("#diagnostics");
    expect(
      await screen.findByRole("heading", { name: "Diagnostics" }),
    ).toHaveFocus();
    expect(screen.getByRole("tab", { selected: true })).toHaveTextContent(
      "Computer",
    );
  });

  it("does not move the page when no link led to the diagnostics", async () => {
    const scroll = vi.fn();
    Element.prototype.scrollIntoView = scroll;
    renderSettings("computer");
    await screen.findByRole("heading", { name: "Diagnostics" });
    expect(scroll).not.toHaveBeenCalled();
  });

  it("shows them as they stand, each with what it does", async () => {
    renderSettings();
    expect(
      await screen.findByLabelText("Name shown for the printer"),
    ).toHaveValue("Saturn");
    expect(document.title).toBe("Printer · Settings · Meepearl");
    fireEvent.click(screen.getByRole("tab", { name: "Files" }));
    const sdcp = screen.getByRole("checkbox", {
      name: "Lychee and ChiTuBox (SDCP)",
    });
    expect(sdcp).toBeChecked();
    expect(sdcp).toHaveAccessibleDescription(/3030/);
    expect(screen.getByRole("checkbox", { name: "UVtools" })).toBeChecked();
    expect(
      screen.getByRole("checkbox", {
        name: "Do not ask when the printer does not answer",
      }),
    ).not.toBeChecked();
    // Said where they are switched: they are not behind the password.
    expect(screen.getByText(/without the password/)).toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
  });

  it("has all its parts, each under one of the tabs", async () => {
    renderSettings("");
    await screen.findAllByRole("tab");
    const under: Record<string, (string | null)[]> = {};
    for (const tab of screen.getAllByRole("tab")) {
      fireEvent.click(tab);
      const panel = screen.getByRole("tabpanel");
      expect(panel).toHaveAccessibleName(tab.textContent!);
      expect(tab).toHaveAttribute("aria-controls", panel.id);
      expect(tab).toHaveAttribute("aria-selected", "true");
      under[tab.textContent!] = within(panel)
        .getAllByRole("heading", { level: 2 })
        .map((title) => title.textContent);
    }
    expect(under).toEqual({
      Upkeep: ["Upkeep"],
      Printer: ["Printer", "Prints"],
      Equipment: [
        "Home Assistant",
        "HomeKit",
        "Follow in a mobile app",
        "MQTT",
        "Robots",
        "Cameras",
      ],
      Resins: ["Resins"],
      Files: ["Files", "Slicers"],
      Access: ["Password", "Access keys", "One-time code", "Recent sign-ins"],
      Appearance: ["Appearance"],
      // What is done there, before the long list.
      Computer: ["Computer", "Backup of the settings", "Diagnostics"],
    });
  });

  it("goes from tab to tab with the arrows", async () => {
    renderSettings("printer");
    const press = (key: string) =>
      fireEvent.keyDown(document.activeElement!, { key });
    const active = () => screen.getByRole("tab", { selected: true });
    (await screen.findByRole("tab", { name: "Printer" })).focus();
    for (const [key, name] of [
      ["ArrowRight", "Equipment"],
      ["ArrowLeft", "Printer"],
      ["Home", "Upkeep"],
      ["ArrowLeft", "Computer"],
      ["ArrowRight", "Upkeep"],
      ["End", "Computer"],
    ]) {
      press(key);
      expect(active(), key).toHaveTextContent(name);
      expect(active(), key).toHaveFocus();
    }
    // The way back of the browser is not an arrow of the row.
    fireEvent.keyDown(document.activeElement!, {
      key: "ArrowLeft",
      altKey: true,
    });
    expect(active()).toHaveTextContent("Computer");
    // One stop for the whole row.
    expect(
      screen.getAllByRole("tab").filter(({ tabIndex }) => tabIndex === 0),
    ).toEqual([active()]);
  });

  it("keeps what was typed while another tab is looked at", async () => {
    renderSettings();
    const name = await screen.findByLabelText("Name shown for the printer");
    fireEvent.change(name, { target: { value: "Mine" } });
    fireEvent.click(screen.getByRole("tab", { name: "Access" }));
    expect(name).not.toBeVisible();
    fireEvent.click(screen.getByRole("tab", { name: "Printer" }));
    expect(name).toBeVisible();
    expect(name).toHaveValue("Mine");
  });

  it("starts at the top of the tab that is opened from further down", async () => {
    const scroll = vi.spyOn(window, "scrollTo").mockImplementation(() => {});
    renderSettings();
    await screen.findByRole("tab", { name: "Files" });
    // In sight, it is left where it is.
    fireEvent.click(screen.getByRole("tab", { name: "Files" }));
    expect(scroll).not.toHaveBeenCalled();
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({
      top: -500,
    } as DOMRect);
    fireEvent.click(screen.getByRole("tab", { name: "Access" }));
    expect(scroll).toHaveBeenCalledWith(0, 0);
  });

  it("points to the upkeep once something is due", async () => {
    vi.mocked(api.upkeep).mockResolvedValue({
      parts: [
        {
          id: "film",
          used: 2,
          secs: 1,
          total: 2,
          unknown: 0,
          since: null,
          changed: false,
          can_undo: false,
          limit: 1,
          remind_at: 1,
          due: true,
          while_printing: false,
          counted_to: null,
        },
      ],
    });
    renderSettings();
    expect(
      await screen.findByRole("tab", { name: "Upkeep (to look at)" }),
    ).toBeInTheDocument();
  });

  it("keeps a switch as soon as it is changed, and says so", async () => {
    const save = vi.spyOn(api, "saveSettings").mockResolvedValue({
      ...shown,
      settings: { ...shown.settings, assume_printer_off: true },
    });
    renderSettings("files");
    const box = await screen.findByRole("checkbox", {
      name: "Do not ask when the printer does not answer",
    });

    fireEvent.click(box);

    await waitFor(() =>
      expect(save).toHaveBeenCalledWith({ assume_printer_off: true }),
    );
    await waitFor(() => expect(box).toBeChecked());
    expect(toast.success).toHaveBeenCalledWith("Saved");
    expect(screen.queryByText(/started again/)).toBeNull();
  });

  it("says that a slicer's switch waits for a restart, and offers one", async () => {
    vi.spyOn(api, "saveSettings").mockResolvedValue({
      ...shown,
      settings: { ...shown.settings, sdcp_enabled: false },
      restart_needed: true,
    });
    const restart = vi.spyOn(api, "restart").mockResolvedValue();
    renderSettings("files");
    fireEvent.click(
      await screen.findByRole("checkbox", {
        name: "Lychee and ChiTuBox (SDCP)",
      }),
    );

    expect(
      await screen.findByText(
        /This change takes effect when Meepearl is started again\./,
      ),
    ).toBeInTheDocument();
    // Said with "Saved" too, where it is sure to be heard and seen: the
    // notice is at the top of the page, and the switch is one of safety.
    expect(toast.success).toHaveBeenCalledWith(
      "Saved. This change takes effect when Meepearl is started again.",
    );
    const restartButton = screen.getByRole("button", {
      name: "Restart Meepearl",
    });
    expect(restartButton).not.toHaveClass("whitespace-normal");
    fireEvent.click(restartButton);
    await waitFor(() => expect(restart).toHaveBeenCalledTimes(1));
    expect(toast.success).toHaveBeenCalledWith(
      "Meepearl is restarting. This page comes back by itself.",
    );
  });

  it("says to restart by hand where it cannot from the page", async () => {
    vi.spyOn(api, "settings").mockResolvedValue({
      ...shown,
      restart_needed: true,
      can_restart: false,
    });
    renderSettings();
    await screen.findByLabelText("Name shown for the printer");
    expect(
      screen.getByText(/Restart Meepearl the way it was started/),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Restart Meepearl" }),
    ).toBeNull();
  });

  it("puts a switch back and says why when it was not kept", async () => {
    vi.spyOn(api, "saveSettings").mockRejectedValue(
      new ApiError(500, "x", "internal_error"),
    );
    renderSettings("files");
    const box = await screen.findByRole("checkbox", { name: "UVtools" });
    fireEvent.click(box);
    await waitFor(() => expect(toast.error).toHaveBeenCalled());
    expect(box).toBeChecked();
  });

  it("keeps the name when its form is sent", async () => {
    const save = vi.spyOn(api, "saveSettings").mockResolvedValue({
      ...shown,
      settings: { ...shown.settings, printer_display_name: "Workshop" },
    });
    renderSettings();
    await screen.findByLabelText("Name shown for the printer");
    type("Name shown for the printer", "Workshop");
    fireEvent.click(screen.getByRole("button", { name: "Save the name" }));

    await waitFor(() =>
      expect(save).toHaveBeenCalledWith({ printer_display_name: "Workshop" }),
    );
    expect(toast.success).toHaveBeenCalledWith("Saved");
  });

  describe("changing the password", () => {
    const fill = async (current: string, next: string, again: string) => {
      await screen.findByLabelText("Current password");
      type("Current password", current);
      type("New password", next);
      type("Repeat the new password", again);
      fireEvent.click(
        screen.getByRole("button", { name: "Change the password" }),
      );
    };

    it("does not send two new ones that differ", async () => {
      const change = vi.spyOn(api, "changePassword").mockResolvedValue();
      renderSettings("access");
      await fill("old words", "new words 1", "new words 2");
      expect(await screen.findByRole("alert")).toHaveTextContent(
        "The two passwords are not the same.",
      );
      expect(change).not.toHaveBeenCalled();
    });

    it("says by its field that the current one is wrong", async () => {
      vi.spyOn(api, "changePassword").mockRejectedValue(
        new ApiError(
          401,
          "This is not the current password.",
          "wrong_password",
        ),
      );
      renderSettings("access");
      await fill("not it", "new words", "new words");
      const alert = await screen.findByRole("alert");
      expect(alert).toHaveTextContent("This is not the current password.");
      const field = screen.getByLabelText("Current password");
      expect(field).toHaveAttribute("aria-invalid", "true");
      expect(document.activeElement).toBe(field);
    });

    it("says by its field that the new one was not taken", async () => {
      vi.spyOn(api, "changePassword").mockRejectedValue(
        new ApiError(
          400,
          "A password must have at least 14 characters.",
          "password_too_short",
        ),
      );
      renderSettings("access");
      await fill("old words", "short", "short");
      await screen.findByRole("alert");
      expect(screen.getByLabelText("New password")).toHaveAttribute(
        "aria-invalid",
        "true",
      );
    });

    it("changes it, says so, and empties the fields", async () => {
      const change = vi.spyOn(api, "changePassword").mockResolvedValue();
      renderSettings("access");
      await fill("old words", "new words", "new words");
      await waitFor(() =>
        expect(change).toHaveBeenCalledWith("old words", "new words"),
      );
      await waitFor(() =>
        expect(toast.success).toHaveBeenCalledWith(
          "Password changed. Other browsers were signed out.",
        ),
      );
      expect(screen.getByLabelText("Current password")).toHaveValue("");
      expect(screen.getByLabelText("New password")).toHaveValue("");
    });
  });

  it("signs out", async () => {
    renderSettings("access");
    fireEvent.click(await screen.findByRole("button", { name: "Sign out" }));
    await waitFor(() => expect(access.signOut).toHaveBeenCalledTimes(1));
  });

  it("says that they could not be fetched, and lets it be tried again", async () => {
    const fetched = vi
      .spyOn(api, "settings")
      .mockRejectedValue(
        new ApiError(0, "Meepearl cannot be reached.", "network"),
      );
    renderSettings();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The settings could not be fetched",
    );
    fetched.mockResolvedValue(shown);
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(
      await screen.findByLabelText("Name shown for the printer"),
    ).toBeInTheDocument();
  });

  it("leaves it to the form to say that the session is over, when fetching", async () => {
    const fetched = vi
      .spyOn(api, "settings")
      .mockRejectedValue(
        new ApiError(
          401,
          "Sign in with Meepearl's password first.",
          "login_required",
        ),
      );
    renderSettings();
    await waitFor(() => expect(fetched).toHaveBeenCalled());
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("leaves it to the form to say that the session is over, when changing the password", async () => {
    const change = vi
      .spyOn(api, "changePassword")
      .mockRejectedValue(
        new ApiError(
          401,
          "Sign in with Meepearl's password first.",
          "login_required",
        ),
      );
    renderSettings("access");
    await screen.findByLabelText("Current password");
    type("Current password", "old words");
    type("New password", "new words!");
    type("Repeat the new password", "new words!");
    fireEvent.click(
      screen.getByRole("button", { name: "Change the password" }),
    );
    await waitFor(() => expect(change).toHaveBeenCalled());
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("says that a password is missing, rather than do nothing", async () => {
    const change = vi.spyOn(api, "changePassword").mockResolvedValue();
    renderSettings("access");
    fireEvent.click(
      await screen.findByRole("button", { name: "Change the password" }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "No password was given.",
    );
    expect(document.activeElement).toBe(
      screen.getByLabelText("Current password"),
    );
    expect(change).not.toHaveBeenCalled();
  });

  it("has a box ticked by its words too, as high as a finger", async () => {
    renderSettings("files");
    const box = await screen.findByRole("checkbox", { name: "UVtools" });
    const label = screen.getByText("UVtools").closest("label")!;
    expect(label).toContainElement(box);
    expect(label).toHaveClass("min-h-11");
    // What it does is read after its name, not as a part of it.
    expect(box).toHaveAccessibleDescription();
  });

  it("shows where the keyboard is on a box that is ticked", async () => {
    renderSettings("files");
    const box = await screen.findByRole("checkbox", { name: "UVtools" });
    // A ring against the box's own fill cannot be seen: it stands off.
    expect(box.className).toContain("focus-visible:ring-offset-2");
  });

  it("takes the notice away once Meepearl is back from its restart", async () => {
    // Left there, it asked for another restart, and each one cuts a
    // file that is being sent.
    const fetched = vi.spyOn(api, "settings").mockResolvedValue({
      ...shown,
      restart_needed: true,
    });
    vi.spyOn(api, "restart").mockResolvedValue();
    renderSettings();
    const button = await screen.findByRole("button", {
      name: "Restart Meepearl",
    });
    // Gone for a moment, then back with nothing left to apply.
    fetched
      .mockRejectedValueOnce(
        new ApiError(0, "Meepearl cannot be reached.", "network"),
      )
      .mockResolvedValue({ ...shown, restart_needed: false });

    fireEvent.click(button);

    expect(
      await screen.findByRole("button", { name: "Restarting…" }),
    ).toHaveAttribute("aria-disabled", "true");
    await waitFor(
      () => expect(screen.queryByText(/takes effect when Meepearl/)).toBeNull(),
      { timeout: 6000 },
    );
  }, 10000);

  it("puts the refusal of a password too common by the new one", async () => {
    vi.spyOn(api, "changePassword").mockRejectedValue(
      new ApiError(
        400,
        "This password is among the first anyone would try. Choose another.",
        "password_too_common",
      ),
    );
    renderSettings("access");
    await screen.findByLabelText("Current password");
    type("Current password", "old words");
    type("New password", "motdepasse");
    type("Repeat the new password", "motdepasse");
    fireEvent.click(
      screen.getByRole("button", { name: "Change the password" }),
    );
    await screen.findByRole("alert");
    expect(screen.getByLabelText("New password")).toHaveAttribute(
      "aria-invalid",
      "true",
    );
    expect(screen.getByLabelText("Current password")).toHaveAttribute(
      "aria-invalid",
      "false",
    );
  });

  it("says that Meepearl is back, and keeps the keyboard's place", async () => {
    const content = document.createElement("main");
    content.id = "content";
    content.tabIndex = -1;
    document.body.appendChild(content);
    try {
      const fetched = vi.spyOn(api, "settings").mockResolvedValue({
        ...shown,
        restart_needed: true,
      });
      vi.spyOn(api, "restart").mockResolvedValue();
      renderSettings();
      const button = await screen.findByRole("button", {
        name: "Restart Meepearl",
      });
      fetched.mockResolvedValue({ ...shown, restart_needed: false });
      button.focus();
      fireEvent.click(button);
      await waitFor(
        () => expect(toast.success).toHaveBeenCalledWith("Meepearl is back."),
        { timeout: 6000 },
      );
      // The button went with the notice it was in. Once the settings
      // have been read again, which takes its time on a busy computer.
      await waitFor(() => expect(document.activeElement).toBe(content), {
        timeout: 6000,
      });
    } finally {
      content.remove();
    }
  }, 10000);

  it("takes an answer that refuses for Meepearl being back", async () => {
    // The session did not outlast the restart: the form to sign in is
    // what shows, and "not back yet" would be false.
    const fetched = vi.spyOn(api, "settings").mockResolvedValue({
      ...shown,
      restart_needed: true,
    });
    vi.spyOn(api, "restart").mockResolvedValue();
    renderSettings();
    const button = await screen.findByRole("button", {
      name: "Restart Meepearl",
    });
    fetched.mockRejectedValue(
      new ApiError(
        401,
        "Sign in with Meepearl's password first.",
        "login_required",
      ),
    );

    fireEvent.click(button);
    await screen.findByRole("button", { name: "Restarting…" });

    // At the first answer, not after a minute of them.
    await waitFor(
      () =>
        expect(
          screen.queryByRole("button", { name: "Restarting…" }),
        ).toBeNull(),
      { timeout: 4000 },
    );
    expect(toast.error).not.toHaveBeenCalled();
  }, 10000);

  it("says so when Meepearl is not back within a minute", async () => {
    const fetched = vi.spyOn(api, "settings").mockResolvedValue({
      ...shown,
      restart_needed: true,
    });
    vi.spyOn(api, "restart").mockResolvedValue();
    renderSettings();
    const button = await screen.findByRole("button", {
      name: "Restart Meepearl",
    });
    fetched.mockRejectedValue(
      new ApiError(0, "Meepearl cannot be reached.", "network"),
    );
    vi.useFakeTimers();
    try {
      fireEvent.click(button);
      await vi.advanceTimersByTimeAsync(61000);
    } finally {
      vi.useRealTimers();
    }
    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(
        expect.stringContaining("Meepearl is not back yet"),
      ),
    );
  });

  it("does not say twice that the session is over", async () => {
    // The form to sign in says it, by the field that takes focus.
    vi.spyOn(api, "saveSettings").mockRejectedValue(
      new ApiError(
        401,
        "Sign in with Meepearl's password first.",
        "login_required",
      ),
    );
    renderSettings("files");
    fireEvent.click(await screen.findByRole("checkbox", { name: "UVtools" }));
    await waitFor(() => expect(api.saveSettings).toHaveBeenCalled());
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(toast.error).not.toHaveBeenCalled();
  });

  it("says once that a restart is waited for, not at each change after", async () => {
    vi.spyOn(api, "settings").mockResolvedValue({
      ...shown,
      restart_needed: true,
    });
    vi.spyOn(api, "saveSettings").mockResolvedValue({
      ...shown,
      settings: { ...shown.settings, assume_printer_off: true },
      restart_needed: true,
    });
    renderSettings("files");
    fireEvent.click(
      await screen.findByRole("checkbox", {
        name: "Do not ask when the printer does not answer",
      }),
    );
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith("Saved"));
  });

  it("sends one change at a time", async () => {
    let done: (kept: SettingsResponse) => void = () => {};
    const save = vi.spyOn(api, "saveSettings").mockReturnValue(
      new Promise((resolve) => {
        done = resolve;
      }),
    );
    renderSettings("files");
    fireEvent.click(await screen.findByRole("checkbox", { name: "UVtools" }));
    fireEvent.click(
      screen.getByRole("checkbox", { name: "Lychee and ChiTuBox (SDCP)" }),
    );
    expect(save).toHaveBeenCalledTimes(1);
    done(shown);
    await waitFor(() => expect(toast.success).toHaveBeenCalled());
  });

  it("says why when signing out did not work", async () => {
    vi.mocked(access.signOut).mockRejectedValue(
      new ApiError(0, "Meepearl cannot be reached.", "network"),
    );
    renderSettings("access");
    fireEvent.click(await screen.findByRole("button", { name: "Sign out" }));
    await waitFor(() => expect(toast.error).toHaveBeenCalled());
  });

  it("says that a restart is waited for in one place that is announced", async () => {
    // The message that says "Saved" says it: the notice, put in the
    // page at the same moment, would have it read out twice.
    vi.spyOn(api, "settings").mockResolvedValue({
      ...shown,
      restart_needed: true,
    });
    renderSettings();
    await screen.findByRole("button", { name: "Restart Meepearl" });
    // The diagnostics have a status of their own: not the notice.
    expect(
      screen.getByText(/started again/).closest('[role="status"]'),
    ).toBeNull();
  });

  it("leaves it to the form to say that the session is over, on restarting", async () => {
    vi.spyOn(api, "settings").mockResolvedValue({
      ...shown,
      restart_needed: true,
    });
    const sent = vi
      .spyOn(api, "restart")
      .mockRejectedValue(
        new ApiError(
          401,
          "Sign in with Meepearl's password first.",
          "login_required",
        ),
      );
    renderSettings();
    fireEvent.click(
      await screen.findByRole("button", { name: "Restart Meepearl" }),
    );
    await waitFor(() => expect(sent).toHaveBeenCalled());
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(toast.error).not.toHaveBeenCalled();
  });

  it("leaves it to the screen that says Meepearl is shut to say so", async () => {
    vi.spyOn(api, "saveSettings").mockRejectedValue(
      new ApiError(503, "Meepearl cannot use the folder.", "state_unavailable"),
    );
    renderSettings("files");
    fireEvent.click(await screen.findByRole("checkbox", { name: "UVtools" }));
    await waitFor(() => expect(api.saveSettings).toHaveBeenCalled());
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(toast.error).not.toHaveBeenCalled();
  });

  it("marks no field as wrong for what is not about a field", async () => {
    vi.spyOn(api, "changePassword").mockRejectedValue(
      new ApiError(500, "Meepearl could not save this.", "state_not_written"),
    );
    renderSettings("access");
    await screen.findByLabelText("Current password");
    type("Current password", "old words");
    type("New password", "new words!");
    type("Repeat the new password", "new words!");
    fireEvent.click(
      screen.getByRole("button", { name: "Change the password" }),
    );
    const said = await screen.findByRole("alert");
    expect(said).toHaveTextContent("Meepearl could not save this.");
    // Read with the field focus went to.
    expect(
      screen.getByLabelText("Current password"),
    ).toHaveAccessibleDescription(/could not save this/);
    // Said again when it happens again.
    fireEvent.click(
      screen.getByRole("button", { name: "Change the password" }),
    );
    await waitFor(() => expect(screen.getByRole("alert")).not.toBe(said));
    for (const label of [
      "Current password",
      "New password",
      "Repeat the new password",
    ]) {
      expect(screen.getByLabelText(label)).toHaveAttribute(
        "aria-invalid",
        "false",
      );
    }
  });
});
