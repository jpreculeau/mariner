import { afterEach, describe, it, expect, vi, beforeEach } from "vitest";
import {
  render,
  screen,
  fireEvent,
  waitFor,
  act,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import Index from "./Index";
import {
  api,
  ApiError,
  type LastPrint,
  type PrintStatusResponse,
} from "@/lib/api";
import { toast } from "@/components/ui/sonner";
import { LanguageProvider, useI18n } from "@/lib/i18n";

vi.mock("@/components/ui/sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));

const printing: PrintStatusResponse = {
  state: "PRINTING",
  selected_file: "dragon.ctb",
  progress: 39.6,
  current_layer: 847,
  layer_count: 2140,
  print_time_secs: 12160,
  time_left_secs: 7340,
};

/** The page's main area, where focus goes when it has nowhere else. */
function withContent(): HTMLElement {
  const content = document.createElement("main");
  content.id = "content";
  content.tabIndex = -1;
  document.body.appendChild(content);
  return content;
}

let queries: QueryClient;

function renderIndex() {
  queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <MemoryRouter>
        <LanguageProvider>
          <Index />
        </LanguageProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("Index", () => {
  it("does not say that it is ready while a print waits to start", async () => {
    vi.spyOn(api, "printStatus").mockResolvedValue({
      ...printing,
      state: "IDLE",
    });
    vi.spyOn(api, "waiting").mockResolvedValue({
      waiting: {
        id: "one",
        file: "a.ctb",
        temperature: null,
        from: 22,
        to: 35,
        ends_at: 1_800_000_000,
        heats: true,
        steady_in: null,
      },
      ended: null,
    });
    renderIndex();
    expect(await screen.findByText("a.ctb")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /files/i })).toBeNull();
  });

  it("says that the supply weakened, during the print and after it", async () => {
    const supply = {
      id: "one",
      file: "dragon.ctb",
      times: 1,
      at_least: false,
      first_at: 1_767_268_800,
      last_at: 1_767_268_800,
    };
    const status = vi
      .spyOn(api, "printStatus")
      .mockResolvedValue({ ...printing, supply });
    const { unmount } = renderIndex();
    expect(await screen.findByText(/weakened during this print/)).toBeVisible();
    unmount();

    status.mockResolvedValue({ ...printing, state: "IDLE", supply });
    renderIndex();
    expect(
      await screen.findByText(/weakened during the last print/),
    ).toBeVisible();
  });

  it("says that the camera sees nothing growing, and after the print too", async () => {
    const not_growing = { id: "one", file: "dragon.ctb", since: 1_767_268_800 };
    const status = vi
      .spyOn(api, "printStatus")
      .mockResolvedValue({ ...printing, not_growing });
    const { unmount } = renderIndex();
    expect(await screen.findByText(/^The camera sees nothing/)).toBeVisible();
    expect(screen.getByRole("button", { name: /pause/i })).toBeVisible();
    unmount();

    status.mockResolvedValue({ ...printing, state: "IDLE", not_growing });
    renderIndex();
    expect(await screen.findByText(/during the last print$/)).toBeVisible();
  });

  it("has nothing to press for a printer that is only watched", async () => {
    const status = vi
      .spyOn(api, "printStatus")
      .mockResolvedValue({ ...printing, only_watched: true });
    const { unmount } = renderIndex();
    expect(await screen.findByText("dragon.ctb")).toBeInTheDocument();
    expect(
      screen.getByText(/^This printer is only watched/),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /pause/i })).toBeNull();
    expect(screen.queryByRole("button", { name: /cancel/i })).toBeNull();
    unmount();

    status.mockResolvedValue({
      ...printing,
      state: "IDLE",
      only_watched: true,
    });
    renderIndex();
    expect(
      await screen.findByText(/^This printer is only watched/),
    ).toBeInTheDocument();
    expect(screen.queryByText("Ready to print")).toBeNull();
    expect(screen.queryByRole("link", { name: /file/i })).toBeNull();
  });

  describe("with a robot", () => {
    const lid = { id: "1", name: "Open the lid" };
    const rest = { robots: [lid], working: null, ended: null };
    const idle = { state: "IDLE", selected_file: "", progress: 0 };

    beforeEach(() => {
      vi.spyOn(api, "printStatus").mockResolvedValue(idle);
      vi.spyOn(api, "lastPrint").mockResolvedValue(null);
      vi.spyOn(api, "plate").mockResolvedValue({
        possible: true,
        can_heat: false,
        moving: null,
        ended: null,
      });
    });

    it.each([null, "late"])(
      "offers nothing else while it works: %s",
      async (why) => {
        const robots = vi.spyOn(api, "robots").mockResolvedValue(rest);
        const { unmount } = renderIndex();
        const offered = [
          await screen.findByRole("button", { name: "Open the lid" }),
          await screen.findByRole("button", { name: "Stir the resin" }),
          screen.getByText("Ready to print"),
        ];
        expect(offered).toHaveLength(3);
        unmount();
        robots.mockResolvedValue({
          ...rest,
          working: { id: "o", name: lid.name, why },
        });
        renderIndex();
        await screen.findByText(
          why ? "Go and see: Open the lid" : "At work: Open the lid",
        );
        expect(screen.queryByRole("button", { name: lid.name })).toBeNull();
        expect(screen.queryByRole("button", { name: /Stir/ })).toBeNull();
        expect(screen.queryByText("Ready to print")).toBeNull();
      },
    );

    it("keeps its question while the printer does not answer", async () => {
      vi.useFakeTimers({ shouldAdvanceTime: true });
      vi.spyOn(api, "robots").mockResolvedValue(rest);
      renderIndex();
      fireEvent.click(await screen.findByRole("button", { name: lid.name }));
      vi.mocked(api.printStatus).mockResolvedValue({
        ...idle,
        state: "CLOSED",
      });
      await act(async () => {
        await vi.advanceTimersByTimeAsync(6_000);
      });
      expect(screen.queryByText("Ready to print")).toBeNull();
      expect(screen.getByRole("dialog")).toHaveTextContent("Is the way clear");
      vi.useRealTimers();
    });
  });

  it("does not make up how far a print is", async () => {
    vi.spyOn(api, "printStatus").mockResolvedValue({
      state: "PRINTING",
      selected_file: "bust.pwmx",
      progress: 0,
      progress_unknown: true,
    });
    renderIndex();
    expect(
      await screen.findByText("The printer does not say how far it is."),
    ).toBeInTheDocument();
    expect(screen.getByText("bust.pwmx")).toBeInTheDocument();
    expect(screen.queryByRole("progressbar")).toBeNull();
    expect(screen.queryByText(/Layer 0/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Stop" }));
    expect(await screen.findByRole("dialog")).toHaveTextContent(
      "A print that was stopped cannot be resumed",
    );
    expect(screen.getByRole("dialog")).not.toHaveTextContent("%");
  });

  it("says how far a file it does not know is, without a layer", async () => {
    const status = vi.spyOn(api, "printStatus").mockResolvedValue({
      state: "STARTING_PRINT",
      selected_file: "usb.ctb",
      progress: 0,
    });
    const { unmount } = renderIndex();
    expect(await screen.findByRole("progressbar")).toHaveAttribute(
      "aria-valuetext",
      "0.0%",
    );
    unmount();
    status.mockResolvedValue({
      state: "PRINTING",
      selected_file: "usb.ctb",
      progress: 30,
    });
    renderIndex();
    expect(await screen.findByRole("progressbar")).toBeInTheDocument();
    expect(screen.queryByText(/^Layer \d/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Stop" }));
    expect(await screen.findByRole("dialog")).toHaveTextContent(
      "usb.ctb is 30% done.",
    );
  });

  it("gives the layer and how far it is without the number of layers", async () => {
    vi.spyOn(api, "printStatus").mockResolvedValue({
      state: "PRINTING",
      selected_file: "stairs.sl1",
      progress: 50,
      current_layer: 150,
    });
    renderIndex();
    expect(await screen.findByText("Layer 150")).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toBeInTheDocument();
    expect(screen.queryByText(/ left$/)).toBeNull();
  });

  it("asks which printer this is, but not during a print", async () => {
    vi.spyOn(api, "settings").mockResolvedValue({
      settings: {
        printer_profile: null,
        printer_display_name: null,
        uvtools_enabled: true,
        sdcp_enabled: true,
        assume_printer_off: false,
        adhesion_check: false,
      },
      restart_needed: false,
      can_restart: true,
      ask_which_printer: true,
    });
    vi.spyOn(api, "profiles").mockResolvedValue({ profiles: [], added: [] });
    vi.spyOn(api, "printStatus").mockResolvedValue({
      ...printing,
      state: "IDLE",
    });
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const content = withContent();
    renderIndex();
    fireEvent.click(await screen.findByRole("button", { name: "Add a model" }));
    expect(screen.getByLabelText("Brand")).toHaveFocus();

    vi.mocked(api.printStatus).mockResolvedValue(printing);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(6_000);
    });
    expect(screen.getByText("dragon.ctb")).toBeInTheDocument();
    expect(screen.queryByLabelText("Brand")).toBeNull();
    expect(content).toHaveFocus();
    vi.useRealTimers();
    content.remove();
  });

  beforeEach(() => {
    vi.restoreAllMocks();
    vi.mocked(toast.error).mockClear();
    vi.mocked(toast.success).mockClear();
    localStorage.clear();
  });

  it("names the page in the browser's tab", async () => {
    vi.spyOn(api, "printStatus").mockResolvedValue(printing);
    renderIndex();
    await screen.findByRole("progressbar");
    expect(document.title).toBe("Home · Meepearl");
  });

  describe("the pause to check that the print holds", () => {
    const shownWith = async (
      check: PrintStatusResponse["adhesion_check"],
      state = "PRINTING",
    ) => {
      vi.spyOn(api, "printStatus").mockResolvedValue({
        ...printing,
        state,
        adhesion_check: check,
      });
      renderIndex();
      await screen.findByRole("button", { name: "Stop" });
      return screen
        .getAllByRole("status")
        .map((area) => area.textContent)
        .join(" ");
    };

    it("asks the reader to go and see, and leaves the choice", async () => {
      const said = await shownWith(
        { progress: "paused", pause_at: 11 },
        "PAUSED",
      );
      expect(said).toContain("Does the print hold on the plate?");
      // The one thing to look at.
      expect(screen.queryByRole("progressbar")).toBeNull();
      expect(screen.getByRole("button", { name: /Resume/ })).toBeVisible();
      expect(screen.getByRole("button", { name: "Stop" })).toBeVisible();
    });

    it.each([
      ["searching", null, "Looking in the file"],
      ["planned", 11, "planned at layer 11."],
      ["asked", 11, "Pausing to check"],
      ["nowhere", null, "no layers made of supports alone"],
      ["missed", 11, "went by before"],
      ["failed", 11, "and went on"],
    ] as const)("says where it stands: %s", async (progress, at, words) => {
      expect(await shownWith({ progress, pause_at: at })).toContain(words);
    });

    it.each([null, undefined])("says nothing without one", async (check) => {
      expect(await shownWith(check)).not.toMatch(/holds/);
    });
  });

  it("has a heading while it waits for the printer", () => {
    vi.spyOn(api, "printStatus").mockReturnValue(new Promise(() => {}));
    renderIndex();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Home");
    // Said to those who cannot see the spinner turn.
    expect(screen.getByRole("status")).toHaveTextContent(
      "Connecting to the printer…",
    );
  });

  it("does not say that Meepearl cannot be reached when it answered that the session is over", async () => {
    // The form to sign in is about to say so; this would be false.
    const asked = vi
      .spyOn(api, "printStatus")
      .mockRejectedValue(
        new ApiError(
          401,
          "Sign in with Meepearl's password first.",
          "login_required",
        ),
      );
    renderIndex();
    await waitFor(() => expect(asked).toHaveBeenCalled());
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByText("Meepearl cannot be reached")).toBeNull();
  });

  it("says that Meepearl cannot be reached, and what to check", async () => {
    vi.spyOn(api, "printStatus").mockRejectedValue(
      new ApiError(0, "Meepearl cannot be reached.", "network"),
    );
    renderIndex();
    expect(
      await screen.findByRole("heading", {
        name: "Meepearl cannot be reached",
      }),
    ).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1 })).toBeInTheDocument();
    expect(
      screen.getByText(/switched on and on the network/),
    ).toBeInTheDocument();
  });

  it("says that the printer does not answer, and what to check", async () => {
    vi.spyOn(api, "printStatus").mockResolvedValue({
      ...printing,
      state: "CLOSED",
    });
    renderIndex();
    expect(
      await screen.findByRole("heading", { name: "Printer not answering" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/by its cable or the network/)).toBeInTheDocument();
    // Where to look further.
    expect(
      screen.getByRole("link", { name: "See the diagnostics" }),
    ).toHaveAttribute("href", "/settings/computer#diagnostics");
  });

  it("shows the last print between two prints, in the local currency", async () => {
    vi.spyOn(api, "printStatus").mockResolvedValue({
      state: "IDLE",
      selected_file: "",
      progress: 0,
    });
    vi.spyOn(api, "lastPrint").mockResolvedValue({
      filename: "dragon.ctb",
      outcome: "completed",
      begin_time: 1_700_000_000,
      end_time: 1_700_003_600,
      duration_secs: 3600,
      layers_printed: 2140,
      layer_count: 2140,
      resin_volume_ml: 42.5,
      resin_weight_g: null,
      resin_cost: 1.8,
      resin_currency: "EUR",
      temperature: null,
      timelapse: null,
      file_gone: false,
    });
    renderIndex();
    expect(
      await screen.findByRole("region", { name: "Last print" }),
    ).toHaveTextContent("€1.80");
  });

  it("says what somebody asked to be reminded of", async () => {
    vi.spyOn(api, "printStatus").mockResolvedValue({
      state: "IDLE",
      selected_file: "",
      progress: 0,
    });
    vi.spyOn(api, "upkeep").mockResolvedValue({
      parts: [
        {
          id: "film",
          used: 30000,
          secs: 0,
          total: 30000,
          unknown: 0,
          since: null,
          changed: false,
          can_undo: false,
          limit: 30000,
          remind_at: 30000,
          due: true,
          while_printing: false,
          counted_to: null,
        },
      ],
    });
    renderIndex();
    expect(
      await screen.findByRole("region", { name: "Upkeep" }),
    ).toHaveTextContent("look for scratches");
  });

  describe("at rest", () => {
    const now = Date.now() / 1000;
    const file = {
      filename: "bust.ctb",
      path: "bust.ctb",
      can_be_printed: true,
      print_time_secs: 7200,
      last_modified: now - 600,
    };
    const over: LastPrint = {
      filename: "dragon.ctb",
      outcome: "completed",
      begin_time: now - 7200,
      end_time: now - 3600,
      duration_secs: 3600,
      layers_printed: 10,
      layer_count: 10,
      resin_volume_ml: null,
      resin_weight_g: null,
      resin_cost: null,
      resin_currency: null,
      temperature: null,
      timelapse: null,
      file_gone: false,
    };
    const headings = async (
      received: typeof file | null,
      last: LastPrint | null,
    ) => {
      vi.spyOn(api, "printStatus").mockResolvedValue({
        state: "IDLE",
        selected_file: "",
        progress: 0,
      });
      vi.spyOn(api, "receivedFile").mockResolvedValue({ file: received });
      vi.spyOn(api, "lastPrint").mockResolvedValue(last);
      vi.spyOn(api, "fileDetails").mockReturnValue(new Promise(() => {}));
      renderIndex();
      await screen.findByRole("link", { name: /^Choose/ });
      await act(() => new Promise((resolve) => setTimeout(resolve, 30)));
      return screen
        .getAllByRole("heading", { level: 2 })
        .map((heading) => heading.textContent);
    };

    it("says that all is ready when there is nothing else", async () => {
      expect(await headings(null, null)).toEqual(["Ready to print"]);
    });

    it("offers no file while a print waits to be warm enough", async () => {
      vi.spyOn(api, "waiting").mockResolvedValue({
        waiting: {
          id: "x",
          file: "other.ctb",
          temperature: null,
          from: 22,
          to: 35,
          ends_at: now + 3000,
          heats: true,
          steady_in: null,
        },
        ended: null,
      });
      vi.spyOn(api, "printStatus").mockResolvedValue({
        state: "IDLE",
        selected_file: "",
        progress: 0,
      });
      vi.spyOn(api, "receivedFile").mockResolvedValue({ file });
      renderIndex();
      await screen.findByText(/other\.ctb/);
      await waitFor(() => expect(api.receivedFile).toHaveBeenCalled());
      await act(() => new Promise((resolve) => setTimeout(resolve, 30)));
      expect(screen.queryByText("bust.ctb")).toBeNull();
    });

    it("keeps its question when the printer misses one answer", async () => {
      await headings(file, null);
      fireEvent.click(screen.getByRole("button", { name: "Print" }));
      await screen.findByRole("dialog");
      vi.mocked(api.printStatus).mockResolvedValue({
        state: "CLOSED",
        selected_file: "",
        progress: 0,
      });
      await act(() => queries.invalidateQueries({ queryKey: ["printStatus"] }));
      await waitFor(() =>
        expect(screen.queryByText(/^Received at/)).toBeNull(),
      );
      expect(screen.getByRole("dialog")).toHaveTextContent("Print bust.ctb?");
    });

    it("does not offer, once printed, what came before the print", async () => {
      await headings(file, null);
      vi.mocked(api.printStatus).mockResolvedValue(printing);
      const look = () =>
        act(() => queries.invalidateQueries({ queryKey: ["printStatus"] }));
      await look();
      await screen.findByText("Layer 847 of 2,140");
      vi.mocked(api.receivedFile).mockReturnValue(new Promise(() => {}));
      vi.mocked(api.printStatus).mockResolvedValue({
        state: "IDLE",
        selected_file: "",
        progress: 0,
      });
      await look();
      await screen.findByText("Ready to print");
      expect(screen.queryByText("bust.ctb")).toBeNull();
    });

    it("gives focus a place to go when the file goes", async () => {
      const content = withContent();
      await headings(file, null);
      screen.getByRole("button", { name: "Details" }).focus();
      vi.mocked(api.receivedFile).mockResolvedValue({ file: null });
      await act(() => queries.invalidateQueries({ queryKey: ["files"] }));
      await screen.findByText("Ready to print");
      await waitFor(() => expect(content).toHaveFocus());
      content.remove();
    });

    it("puts first what came last", async () => {
      expect(await headings(file, over)).toEqual([
        "bust.ctb",
        "Print completed",
      ]);
    });

    it("puts a print that ended since before the file", async () => {
      const before = { ...file, last_modified: now - 4000 };
      expect(await headings(before, over)).toEqual([
        "Print completed",
        "bust.ctb",
      ]);
    });

    it("says less of a print that ended long ago", async () => {
      const old = { ...over, end_time: now - 13 * 3600 };
      expect(await headings(null, old)).toEqual([
        "Ready to print",
        "Last print",
      ]);
      expect(
        screen.queryByRole("button", { name: /same file again/ }),
      ).toBeNull();
    });
  });

  it("does not ask for the last print while one is under way", async () => {
    vi.spyOn(api, "printStatus").mockResolvedValue({
      ...printing,
      ends_at: Math.floor(Date.now() / 1000) + 7340,
      time_left_source: "file",
    });
    const lastPrint = vi.spyOn(api, "lastPrint");
    renderIndex();
    expect(
      await screen.findByText(/from the slicer's estimate/),
    ).toBeInTheDocument();
    expect(lastPrint).not.toHaveBeenCalled();
  });

  it("counts the time gone by from how long the print should take", async () => {
    vi.spyOn(api, "printStatus").mockResolvedValue({
      ...printing,
      print_time_secs: 7200,
      expected_secs: 9000,
      time_left_secs: 8400,
      ends_at: Math.floor(Date.now() / 1000) + 8400,
      time_left_source: "history",
    });
    renderIndex();
    expect(
      await screen.findByText(/how long your past prints took/),
    ).toBeInTheDocument();
    expect(screen.getByText(/10m/)).toBeInTheDocument();
  });

  it("asks for the last print again when another one is over", async () => {
    const idle = { state: "IDLE", selected_file: "", progress: 0 };
    const status = vi.spyOn(api, "printStatus").mockResolvedValue(idle);
    const print: LastPrint = {
      filename: "first.ctb",
      outcome: "completed",
      begin_time: 1_700_000_000,
      end_time: 1_700_003_600,
      duration_secs: 3600,
      layers_printed: 10,
      layer_count: 10,
      resin_volume_ml: null,
      resin_weight_g: null,
      resin_cost: null,
      resin_currency: null,
      temperature: null,
      timelapse: null,
      file_gone: false,
    };
    const last = vi.spyOn(api, "lastPrint").mockResolvedValue(print);
    const client = new QueryClient();
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <Index />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await screen.findByText("first.ctb");
    status.mockResolvedValue(printing);
    await act(() => client.invalidateQueries({ queryKey: ["printStatus"] }));
    await screen.findByRole("progressbar");
    expect(screen.queryByText("first.ctb")).toBeNull();
    status.mockResolvedValue(idle);
    last.mockResolvedValue({ ...print, filename: "second.ctb" });
    await act(() => client.invalidateQueries({ queryKey: ["printStatus"] }));
    expect(await screen.findByText("second.ctb")).toBeInTheDocument();
  });

  it("keeps asking for the last print while the printer is ready", async () => {
    // Meepearl writes a print down some seconds after the printer is seen
    // ready again: the first answer is still about the print before it.
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      vi.spyOn(api, "printStatus").mockResolvedValue({
        state: "IDLE",
        selected_file: "",
        progress: 0,
      });
      const print: LastPrint = {
        filename: "before.ctb",
        outcome: "completed",
        begin_time: 1_700_000_000,
        end_time: 1_700_003_600,
        duration_secs: 3600,
        layers_printed: 10,
        layer_count: 10,
        resin_volume_ml: null,
        resin_weight_g: null,
        resin_cost: null,
        resin_currency: null,
        temperature: null,
        timelapse: null,
        file_gone: false,
      };
      const last = vi.spyOn(api, "lastPrint").mockResolvedValue(print);
      renderIndex();
      await screen.findByText("before.ctb");
      // The files printed before change with it.
      const printed = vi
        .spyOn(api, "printedFiles")
        .mockResolvedValue({ files: [] });
      last.mockResolvedValue({
        ...print,
        filename: "just-ended.ctb",
        end_time: print.end_time + 60,
      });
      await act(() => vi.advanceTimersByTimeAsync(15_000));
      expect(screen.getByText("just-ended.ctb")).toBeInTheDocument();
      expect(screen.queryByText("before.ctb")).toBeNull();
      expect(printed).toHaveBeenCalledTimes(1);
    } finally {
      vi.useRealTimers();
    }
  });

  describe("the files printed before", () => {
    const idle = { state: "IDLE", selected_file: "", progress: 0 };
    let content: HTMLElement;

    beforeEach(() => {
      vi.useFakeTimers({ shouldAdvanceTime: true });
      content = withContent();
      vi.spyOn(api, "printStatus").mockResolvedValue(idle);
      vi.spyOn(api, "lastPrint").mockResolvedValue(null);
      vi.spyOn(api, "fileDetails").mockRejectedValue(new Error("unread"));
      vi.spyOn(api, "beforePrint").mockResolvedValue({
        question: null,
        later: null,
      });
      vi.spyOn(api, "printerCommand").mockResolvedValue(undefined);
      vi.spyOn(api, "printedFiles").mockResolvedValue({
        files: [
          {
            filename: "dragon.ctb",
            path: "dragon.ctb",
            can_be_printed: true,
            prints: {
              completed: 2,
              stopped: 0,
              unknown: 0,
              last_outcome: "completed",
              last_end_time: 1_700_000_000,
            },
          },
        ],
      });
    });

    afterEach(() => {
      vi.useRealTimers();
      content.remove();
    });

    async function openIt() {
      renderIndex();
      const file = await screen.findByRole("button", { name: /^dragon/ });
      file.focus();
      fireEvent.click(file);
      const start = await screen.findByRole("button", { name: "Yes, print" });
      await waitFor(() =>
        expect(start).not.toHaveAttribute("aria-disabled", "true"),
      );
      return start;
    }

    it("go once one is printing, and focus with them", async () => {
      const start = await openIt();
      fireEvent.click(start);
      // In two steps: the window goes, then gives focus back.
      await act(() => vi.advanceTimersByTimeAsync(0));
      await act(() => vi.advanceTimersByTimeAsync(500));
      // Back where it was, on the file, until the printer has begun.
      expect(screen.queryByRole("dialog")).toBeNull();
      expect(screen.getByRole("button", { name: /dragon/ })).toHaveFocus();
      vi.mocked(api.printStatus).mockResolvedValue(printing);
      await act(() => vi.advanceTimersByTimeAsync(6_000));
      expect(screen.queryByText("Print again")).toBeNull();
      expect(content).toHaveFocus();
    });

    it("give focus to the page when the one that had it is gone", async () => {
      vi.mocked(api.printerCommand).mockRejectedValue(
        new ApiError(404, "It is no longer there.", "file_gone"),
      );
      const start = await openIt();
      // The list comes once the window is closed, as over a network.
      vi.mocked(api.printedFiles).mockImplementation(
        () =>
          new Promise((resolve) =>
            setTimeout(() => resolve({ files: [] }), 800),
          ),
      );
      fireEvent.click(start);
      await act(() => vi.advanceTimersByTimeAsync(0));
      await act(() => vi.advanceTimersByTimeAsync(400));
      expect(screen.queryByRole("dialog")).toBeNull();
      expect(screen.getByRole("button", { name: /dragon/ })).toHaveFocus();
      await act(() => vi.advanceTimersByTimeAsync(600));
      expect(screen.queryByText("Print again")).toBeNull();
      expect(content).toHaveFocus();
    });

    it("give focus to the page when Meepearl answers no more", async () => {
      renderIndex();
      const file = await screen.findByRole("button", { name: /^dragon/ });
      file.focus();
      vi.mocked(api.printStatus).mockRejectedValue(new Error("away"));
      await act(() => vi.advanceTimersByTimeAsync(12_000));
      expect(file).not.toBeInTheDocument();
      expect(content).toHaveFocus();
    });

    it("are not asked for while one is printing", async () => {
      vi.mocked(api.printStatus).mockResolvedValue(printing);
      renderIndex();
      await screen.findByRole("progressbar");
      expect(api.printedFiles).not.toHaveBeenCalled();
    });

    it("are not offered while a print waits to be warm enough", async () => {
      vi.spyOn(api, "waiting").mockResolvedValue({
        waiting: {
          id: "x",
          file: "other.ctb",
          temperature: null,
          from: 22,
          to: 35,
          ends_at: 1_800_000_000,
          heats: true,
          steady_in: null,
        },
        ended: null,
      });
      renderIndex();
      await screen.findByText("other.ctb");
      await act(() => vi.advanceTimersByTimeAsync(100));
      expect(screen.queryByRole("region", { name: "Print again" })).toBeNull();
    });

    it("leave the one opened to be read when the printer is silent", async () => {
      const start = await openIt();
      vi.mocked(api.printStatus).mockResolvedValue({
        ...idle,
        state: "CLOSED",
      });
      await act(() => vi.advanceTimersByTimeAsync(6_000));
      expect(screen.queryByText("Print again")).toBeNull();
      expect(start).toBeInTheDocument();
      // Closed meanwhile, it has nowhere of its own to go back to.
      fireEvent.click(screen.getByRole("button", { name: "Close" }));
      await act(() => vi.advanceTimersByTimeAsync(6_000));
      expect(content).toHaveFocus();
    });
  });

  it("says that a print was paused", async () => {
    vi.spyOn(api, "printStatus").mockResolvedValue(printing);
    vi.spyOn(api, "printerCommand").mockResolvedValue();
    renderIndex();

    fireEvent.click(await screen.findByRole("button", { name: "Pause" }));

    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith("Print paused"),
    );
    expect(api.printerCommand).toHaveBeenCalledWith("pause_print");
  });

  it("leaves it to the form to say that the session is over", async () => {
    vi.spyOn(api, "printStatus").mockResolvedValue(printing);
    const sent = vi
      .spyOn(api, "printerCommand")
      .mockRejectedValue(
        new ApiError(
          401,
          "Sign in with Meepearl's password first.",
          "login_required",
        ),
      );
    renderIndex();
    fireEvent.click(await screen.findByRole("button", { name: "Pause" }));
    await waitFor(() => expect(sent).toHaveBeenCalled());
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(toast.error).not.toHaveBeenCalled();
  });

  it("says why a command was not taken", async () => {
    vi.spyOn(api, "printStatus").mockResolvedValue(printing);
    vi.spyOn(api, "printerCommand").mockRejectedValue(
      new ApiError(503, "The printer did not answer.", "printer_not_answering"),
    );
    renderIndex();

    fireEvent.click(await screen.findByRole("button", { name: "Pause" }));

    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(
        "The printer did not answer.",
        expect.stringMatching(/^errors\.error-/),
      ),
    );
    expect(toast.success).not.toHaveBeenCalled();
    // And the button can be pressed again.
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Pause" })).not.toHaveAttribute(
        "aria-disabled",
        "true",
      ),
    );
  });

  it("stops a print only once confirmed, and says so", async () => {
    vi.spyOn(api, "printStatus").mockResolvedValue(printing);
    vi.spyOn(api, "printerCommand").mockResolvedValue();
    renderIndex();

    fireEvent.click(await screen.findByRole("button", { name: "Stop" }));
    expect(api.printerCommand).not.toHaveBeenCalled();
    fireEvent.click(
      await screen.findByRole("button", { name: "Stop the print" }),
    );

    await waitFor(() =>
      expect(api.printerCommand).toHaveBeenCalledWith("cancel_print"),
    );
    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith("Print stopped"),
    );
  });

  it("does not go on showing a state it no longer knows", async () => {
    // Meepearl stopped answering during a print: what it last said of the
    // printer is not what the printer is doing now, and is given its time.
    vi.spyOn(api, "printStatus")
      .mockResolvedValueOnce(printing)
      .mockRejectedValue(
        new ApiError(0, "Meepearl cannot be reached.", "network"),
      );
    vi.spyOn(api, "printerCommand").mockRejectedValue(
      new ApiError(0, "Meepearl cannot be reached.", "network"),
    );
    renderIndex();

    fireEvent.click(await screen.findByRole("button", { name: "Pause" }));

    expect(
      await screen.findByRole("heading", { name: /^Last heard from at / }),
    ).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(
      "The print may be going on. Check that the computer running Meepearl",
    );
    expect(screen.getByRole("progressbar")).toBeInTheDocument();
    // Nothing to press that could not be carried out.
    expect(screen.queryByRole("button", { name: "Pause" })).toBeNull();
    expect(screen.queryByText("Printing")).toBeNull();
  });

  it("says that a silent printer was printing, also to a page just opened", async () => {
    const seen_at = new Date(2026, 0, 1, 14, 32).getTime() / 1000;
    vi.spyOn(api, "printStatus").mockResolvedValue({
      state: "CLOSED",
      selected_file: "",
      progress: 0,
      last_seen: { ...printing, state: "PAUSED", ends_at: null, seen_at },
    });
    renderIndex();
    expect(
      await screen.findByRole("heading", { name: /^Last heard from at 2:32/ }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/^The print was paused. The printer does not answer/),
    ).toBeInTheDocument();
    expect(screen.queryByText("Printer not answering")).toBeNull();
  });

  it.each([
    ["PRINTING", true],
    ["PAUSED", false],
  ])(
    "has the camera say whether a print goes on that was %s: %s",
    async (state, said) => {
      vi.spyOn(api, "cameras").mockResolvedValue({
        cameras: [{ id: "a", name: "Vat", taken_at: null, problem: null }],
      });
      vi.spyOn(api, "printStatus").mockResolvedValue({
        state: "CLOSED",
        selected_file: "",
        progress: 0,
        last_seen: { ...printing, state, ends_at: null, seen_at: 1767277920 },
      });
      renderIndex();
      await screen.findByRole("heading", { name: /^Last heard from at/ });
      await screen.findByText("Vat");
      expect(
        screen.queryByText(/looking for something that moves/) !== null,
      ).toBe(said);
    },
  );

  it("says how a command went in the language of the page as it is then", async () => {
    // Changed while the printer was answering.
    function Switch() {
      const { setLang } = useI18n();
      return <button onClick={() => setLang("fr")}>switch</button>;
    }
    let done: () => void = () => {};
    vi.spyOn(api, "printStatus").mockResolvedValue(printing);
    vi.spyOn(api, "printerCommand").mockReturnValue(
      new Promise<void>((resolve) => (done = resolve)),
    );
    render(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter>
          <LanguageProvider>
            <Switch />
            <Index />
          </LanguageProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    fireEvent.click(await screen.findByRole("button", { name: "Pause" }));
    fireEvent.click(screen.getByRole("button", { name: "switch" }));

    await act(async () => done());

    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith("Impression en pause"),
    );
  });

  it("asks the printer again where it is once a command was sent", async () => {
    const status = vi.spyOn(api, "printStatus").mockResolvedValue(printing);
    vi.spyOn(api, "printerCommand").mockResolvedValue();
    renderIndex();
    fireEvent.click(await screen.findByRole("button", { name: "Pause" }));

    await waitFor(() => expect(status.mock.calls.length).toBeGreaterThan(1));
  });

  it("is read in French by a French reader", async () => {
    vi.spyOn(navigator, "languages", "get").mockReturnValue(["fr-FR"]);
    vi.spyOn(api, "printStatus").mockResolvedValue(printing);
    vi.spyOn(api, "printerCommand").mockRejectedValue(
      new ApiError(500, "The printer did not answer.", "printer_error"),
    );
    renderIndex();

    fireEvent.click(await screen.findByRole("button", { name: "Pause" }));

    await waitFor(() =>
      expect(vi.mocked(toast.error).mock.calls[0][0]).toContain(
        "n'a pas accepté la commande",
      ),
    );
    expect(document.title).toBe("Accueil · Meepearl");
    expect(screen.getByText(/^Couche 847 sur 2\s140$/)).toBeInTheDocument();
    // Figures as French writes them.
    expect(screen.getByText(/1 h 20 min/)).toBeInTheDocument();
    expect(
      screen.getByRole("progressbar", { name: "Avancement de l'impression" }),
    ).toHaveAttribute("aria-valuetext", "39,6\u00a0%");
  });

  it("gives focus a place to go when the print it was on is over", async () => {
    const content = withContent();
    try {
      const status = vi.spyOn(api, "printStatus").mockResolvedValue(printing);
      vi.spyOn(api, "printerCommand").mockResolvedValue();
      renderIndex();
      const pause = await screen.findByRole("button", { name: "Pause" });
      pause.focus();
      status.mockResolvedValue({ ...printing, state: "IDLE" });

      fireEvent.click(pause);

      await screen.findByText("Choose a file");
      expect(document.activeElement).toBe(content);
    } finally {
      content.remove();
    }
  });

  it("gives focus a place to go when Meepearl stops answering", async () => {
    const content = withContent();
    try {
      const status = vi.spyOn(api, "printStatus").mockResolvedValue(printing);
      vi.spyOn(api, "printerCommand").mockResolvedValue();
      renderIndex();
      const pause = await screen.findByRole("button", { name: "Pause" });
      pause.focus();
      status.mockRejectedValue(
        new ApiError(0, "Meepearl cannot be reached.", "network"),
      );

      fireEvent.click(pause);

      await screen.findByRole("heading", { name: /^Last heard from/ });
      expect(document.activeElement).toBe(content);
    } finally {
      content.remove();
    }
  });

  it("moves focus once for a print that is over, not at every change after", async () => {
    const content = withContent();
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    try {
      const status = vi.spyOn(api, "printStatus").mockResolvedValue(printing);
      vi.spyOn(api, "printerCommand").mockResolvedValue();
      render(
        <QueryClientProvider client={client}>
          <MemoryRouter>
            <LanguageProvider>
              <Index />
            </LanguageProvider>
          </MemoryRouter>
        </QueryClientProvider>,
      );
      const pause = await screen.findByRole("button", { name: "Pause" });
      pause.focus();
      status.mockResolvedValue({ ...printing, state: "IDLE" });
      fireEvent.click(pause);
      await screen.findByText("Choose a file");
      expect(document.activeElement).toBe(content);

      // The reader puts focus nowhere; the printer then stops answering.
      act(() => content.blur());
      expect(document.activeElement).toBe(document.body);
      status.mockResolvedValue({ ...printing, state: "CLOSED" });
      await act(async () => {
        await client.invalidateQueries({ queryKey: ["printStatus"] });
      });
      await screen.findByText("Printer not answering");

      expect(document.activeElement).toBe(document.body);
    } finally {
      content.remove();
    }
  });
});
