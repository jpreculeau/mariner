import { useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import {
  focusManager,
  onlineManager,
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { AccessContext, type AccessState } from "@/lib/access";
import { FileDetailDialog } from "./FileDetailDialog";
import { ReceivedFile } from "./ReceivedFile";
import { StartDialog } from "./StartDialog";
import { toast } from "@/components/ui/sonner";
import {
  api,
  ApiError,
  type BeforePrint,
  type FileDetailsResponse,
  type FileEntry,
  type LastPrint,
  type WarmthQuestion,
} from "@/lib/api";

vi.mock("@/components/ui/sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));

const file = {
  filename: "bust.ctb",
  path: "bust.ctb",
  can_be_printed: true,
  print_time_secs: 7200,
  last_modified: 1_790_000_000,
};
const details: FileDetailsResponse = {
  filename: "bust.ctb",
  path: "bust.ctb",
  bed_size_mm: [196, 122, 210],
  height_mm: 42.5,
  layer_count: 850,
  layer_height_mm: 0.05,
  resolution: [4098, 2560],
  print_time_secs: 7200,
  resin_volume_ml: 34,
  resin_weight_g: null,
  resin_cost: null,
  resin_currency: null,
  misfit: null,
  fits: true,
  prints: null,
  vat_ml: null,
  adhesion_check: true,
  too_tall_mm: null,
  inside: { done: true, found: null, layer: null },
};
const saturn = {
  brand: "ELEGOO",
  model: "Saturn S",
  resolution: "4098x2560",
  xyz_size: "196.704x122.88x210",
  vat_ml: 500,
};

/** As the page has them. */
function Shown({ sent }: { sent: FileEntry }) {
  const [toPrint, setToPrint] = useState<FileEntry | null>(null);
  const [toRead, setToRead] = useState<FileEntry | null>(null);
  return (
    <>
      <ReceivedFile file={sent} onPrint={setToPrint} onDetails={setToRead} />
      {toPrint && (
        <StartDialog file={toPrint} onClose={() => setToPrint(null)} />
      )}
      {toRead && (
        <FileDetailDialog
          file={toRead}
          open
          onOpenChange={() => setToRead(null)}
        />
      )}
    </>
  );
}

function draw(
  more: Partial<FileDetailsResponse> | null = {},
  printer = true,
  fromInternet = false,
) {
  vi.spyOn(api, "fileDetails").mockReturnValue(
    more ? Promise.resolve({ ...details, ...more }) : new Promise(() => {}),
  );
  vi.spyOn(api, "settings").mockResolvedValue({
    settings: {
      printer_profile: printer ? saturn : null,
      printer_display_name: null,
      uvtools_enabled: true,
      sdcp_enabled: true,
      assume_printer_off: false,
      adhesion_check: true,
    },
    restart_needed: false,
    can_restart: true,
    ask_which_printer: false,
  });
  vi.spyOn(api, "equipment").mockResolvedValue({
    equipment: [],
    temperature: { degrees: 21.4, unit: "°C" },
    problem: null,
  });
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const page = (sent: FileEntry) => (
    <QueryClientProvider client={client}>
      <AccessContext.Provider value={{ fromInternet } as AccessState}>
        <MemoryRouter>
          <Shown sent={sent} />
        </MemoryRouter>
      </AccessContext.Provider>
    </QueryClientProvider>
  );
  const { rerender } = render(page(file));
  return (sent: FileEntry) => rerender(page(sent));
}
const ask = async () => {
  fireEvent.click(screen.getByRole("button", { name: "Print" }));
  return screen.findByRole("dialog");
};
const yes = (name = "Yes, print") => screen.findByRole("button", { name });

describe("the file received last", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.mocked(toast.error).mockClear();
    vi.mocked(toast.success).mockClear();
    vi.spyOn(api, "beforePrint").mockResolvedValue({
      question: null,
      later: null,
    });
  });

  it("is shown with what it takes", async () => {
    draw();
    expect(screen.getByRole("heading", { name: "bust.ctb" })).toBeVisible();
    expect(screen.getByText(/^Received at/)).toBeVisible();
    expect(await screen.findByText(/34 ml/)).toBeVisible();
    expect(screen.getByText("Would end around")).toBeVisible();
  });

  it("would end when the prints before it say", async () => {
    vi.spyOn(Date, "now").mockReturnValue(new Date(2026, 0, 1, 12).getTime());
    const show = draw({ expected_secs: 9000 });
    show({ ...file, expected_secs: 9000 });
    expect(
      screen.getByText("Would end around").nextElementSibling,
    ).toHaveTextContent(/^2:30\sPM/);
    const dialog = await ask();
    await waitFor(() =>
      expect(dialog).toHaveTextContent(/Would end around 2:30\sPM/),
    );
  });

  describe("with the resin stirred first", () => {
    const before = (minutes?: number) =>
      vi.spyOn(api, "beforePrint").mockResolvedValue({
        question: null,
        later: null,
        stir: minutes === undefined ? null : { minutes },
      });
    const box = (dialog: HTMLElement) =>
      within(dialog).findByRole("checkbox", { name: "Stir the resin first" });
    beforeEach(() => localStorage.clear());

    it("does as the settings say", async () => {
      before(12);
      const start = vi
        .spyOn(api, "printerCommand")
        .mockResolvedValue({ stirring: true });
      draw();
      const dialog = await ask();
      expect(await box(dialog)).toBeChecked();
      expect(within(dialog).getByLabelText("For")).toHaveValue("12");
      fireEvent.click(await yes());
      await waitFor(() =>
        expect(toast.success).toHaveBeenCalledWith(
          "The resin is stirred first",
        ),
      );
      expect(start.mock.calls[0][5]).toBe(12);
    });

    it("can be left out this time", async () => {
      before(5);
      const start = vi.spyOn(api, "printerCommand").mockResolvedValue();
      draw();
      const dialog = await ask();
      fireEvent.click(await box(dialog));
      expect(within(dialog).queryByLabelText("For")).toBeNull();
      fireEvent.click(await yes());
      await waitFor(() => expect(start).toHaveBeenCalled());
      expect(start.mock.calls[0][5]).toBeUndefined();
    });

    it("can be asked for this time", async () => {
      before(0);
      const start = vi.spyOn(api, "printerCommand").mockResolvedValue();
      draw();
      const dialog = await ask();
      const tick = await box(dialog);
      expect(tick).not.toBeChecked();
      fireEvent.click(tick);
      expect(within(dialog).getByLabelText("For")).toHaveValue("5");
      fireEvent.change(within(dialog).getByLabelText("For"), {
        target: { value: "3" },
      });
      // Ticked again, it is for as long as it was.
      fireEvent.click(tick);
      fireEvent.click(tick);
      expect(within(dialog).getByLabelText("For")).toHaveValue("3");
      fireEvent.click(await yes());
      await waitFor(() => expect(start).toHaveBeenCalled());
      expect(start.mock.calls[0][5]).toBe(3);
    });

    it("is not offered where the plate cannot do it", async () => {
      before();
      draw();
      const dialog = await ask();
      await yes();
      expect(within(dialog).queryByText("Stir the resin first")).toBeNull();
    });
  });

  describe("to be over at a given time", () => {
    const choose = async (dialog: HTMLElement, time?: string) => {
      fireEvent.click(
        await within(dialog).findByRole("checkbox", {
          name: "Finish at a time I choose",
        }),
      );
      const field = within(dialog).getByLabelText("Finished around");
      if (time !== undefined)
        fireEvent.change(field, { target: { value: time } });
      return field;
    };

    beforeEach(() => {
      localStorage.clear();
      vi.useFakeTimers({ shouldAdvanceTime: true });
      vi.setSystemTime(new Date(2026, 0, 1, 22, 0));
      vi.spyOn(api, "beforePrint").mockResolvedValue({
        question: null,
        later: null,
      });
    });
    afterEach(() => vi.useRealTimers());

    it("starts sooner still for the resin to be stirred", async () => {
      vi.mocked(api.beforePrint).mockResolvedValue({
        question: null,
        later: null,
        stir: { minutes: 10 },
      });
      const start = vi.spyOn(api, "printerCommand").mockResolvedValue();
      draw({ expected_secs: 9000 });
      const dialog = await ask();
      await choose(dialog, "07:00");
      // Ten minutes, and what it takes besides.
      expect(dialog).toHaveTextContent(
        /The resin is stirred around 4:18\sAM, Jan 2/,
      );
      fireEvent.click(await yes("Set for later"));
      await waitFor(() => expect(start).toHaveBeenCalled());
      expect(start.mock.calls[0][5]).toBe(10);
    });

    it("starts later, by how long the print takes", async () => {
      const start = vi.spyOn(api, "printerCommand").mockResolvedValue();
      draw({ expected_secs: 9000 });
      const dialog = await ask();
      const field = await choose(dialog);
      expect(field).toHaveValue("08:00");
      fireEvent.change(field, { target: { value: "07:00" } });
      expect(dialog).toHaveTextContent(/Starts around 4:30\sAM, Jan 2/);
      expect(dialog).toHaveTextContent("Leave the printer on, the plate empty");
      expect(dialog).not.toHaveTextContent("Would end around");
      expect(dialog).not.toHaveTextContent("The heater");
      expect(screen.queryByRole("button", { name: "Yes, print" })).toBeNull();
      fireEvent.click(await yes("Set for later"));
      await waitFor(() =>
        expect(toast.success).toHaveBeenCalledWith(
          "The print is set for later",
        ),
      );
      const [command, path, , warmth, finishIn] = start.mock.calls[0];
      expect([command, path, warmth]).toEqual([
        "start_print",
        "bust.ctb",
        undefined,
      ]);
      expect(finishIn).toBeGreaterThan(9 * 3600 - 60);
      expect(finishIn).toBeLessThanOrEqual(9 * 3600);
      // Offered first for the next one.
      expect(localStorage.getItem("meepearl.finishAt")).toBe("07:00");
    });

    it("says that it heats, and asks for a time", async () => {
      const start = vi.spyOn(api, "printerCommand").mockResolvedValue();
      vi.mocked(api.beforePrint).mockResolvedValue({
        question: null,
        later: { from: 22, to: 28, heats: true },
      });
      draw();
      const dialog = await ask();
      const field = await choose(dialog);
      expect(
        await within(dialog).findByText(/The heater comes on a little before/),
      ).toBeVisible();
      fireEvent.change(field, { target: { value: "" } });
      const button = await yes("Set for later");
      expect(button).toHaveAttribute("aria-disabled", "true");
      expect(dialog).toHaveTextContent("Choose a time.");
      expect(field).toHaveAccessibleDescription("Choose a time.");
      fireEvent.click(button);
      expect(start).not.toHaveBeenCalled();
    });

    it("sets nothing for later without knowing whether it heats", async () => {
      const start = vi.spyOn(api, "printerCommand").mockResolvedValue();
      vi.mocked(api.beforePrint).mockRejectedValue(new Error("silent"));
      draw();
      const dialog = await ask();
      await choose(dialog);
      await waitFor(() =>
        expect(dialog).toHaveTextContent("Whether the heater would come on"),
      );
      const button = await yes("Set for later");
      expect(button).toHaveAttribute("aria-disabled", "true");
      fireEvent.click(button);
      expect(start).not.toHaveBeenCalled();
    });

    it("never turns into a print that starts now", async () => {
      const start = vi.spyOn(api, "printerCommand").mockResolvedValue();
      const waiting = vi
        .spyOn(api, "waiting")
        .mockResolvedValue({ waiting: null, ended: null });
      draw();
      const dialog = await ask();
      await choose(dialog);
      expect(dialog).toHaveTextContent("Starts around");
      // Set for later from another page meanwhile.
      waiting.mockResolvedValue({
        waiting: {
          id: "1",
          file: "orc.ctb",
          temperature: null,
          from: 22,
          to: 28,
          ends_at: 1_790_100_000,
          starts_at: 1_790_007_200,
          heats: false,
          steady_in: null,
        },
        ended: null,
      });
      await act(() => vi.advanceTimersByTimeAsync(60_000));
      await waitFor(() =>
        expect(dialog).toHaveTextContent("Another print is already waiting"),
      );
      const button = await yes("Set for later");
      expect(button).toHaveAttribute("aria-disabled", "true");
      fireEvent.click(button);
      expect(screen.queryByRole("button", { name: "Yes, print" })).toBeNull();
      expect(start).not.toHaveBeenCalled();
      // Whoever chose a time can still do without it.
      fireEvent.click(
        within(dialog).getByRole("checkbox", { name: /a time I choose/ }),
      );
      await yes();
    });

    it("is not paused to see that it holds, unless asked for", async () => {
      const start = vi.spyOn(api, "printerCommand").mockResolvedValue();
      draw();
      const dialog = await ask();
      const holds = await within(dialog).findByRole("checkbox", {
        name: /^Pause to check that it holds/,
      });
      expect(holds).toBeChecked();
      await choose(dialog);
      expect(holds).not.toBeChecked();
      expect(dialog).not.toHaveTextContent("it will not be over in time");
      fireEvent.click(holds);
      expect(dialog).toHaveTextContent("it will not be over in time");
      fireEvent.click(holds);
      fireEvent.click(await yes("Set for later"));
      await waitFor(() => expect(start).toHaveBeenCalled());
      expect(start.mock.calls[0][2]).toBe(false);
    });

    it("is not offered from the Internet, nor for a file without a length", async () => {
      draw({}, true, true);
      let dialog = await ask();
      await yes();
      await waitFor(() => expect(dialog).toHaveTextContent("Takes 34"));
      expect(within(dialog).queryByText(/a time I choose/)).toBeNull();
      cleanup();
      draw({ print_time_secs: 0 });
      dialog = await ask();
      await waitFor(() => expect(dialog).toHaveTextContent("Takes 34"));
      expect(within(dialog).queryByText(/a time I choose/)).toBeNull();
    });
  });

  it("is printed only once it was said that the printer is ready", async () => {
    const start = vi.spyOn(api, "printerCommand").mockResolvedValue();
    draw();
    const dialog = await ask();
    for (const known of [
      "Print bust.ctb?",
      "Made for your printer (ELEGOO Saturn S)",
      "Takes 34 ml of resin: a full vat holds enough",
      "21.4 °C",
      "Would end around",
      "Is the plate empty, the vat filled, and the lid closed?",
    ]) {
      await waitFor(() => expect(dialog).toHaveTextContent(known));
    }
    expect(start).not.toHaveBeenCalled();
    // A hasty Enter starts nothing.
    expect(screen.getByRole("button", { name: "Not yet" })).toHaveFocus();
    const button = await yes();
    act(() => {
      button.click();
      button.click();
    });
    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith("Print started"),
    );
    expect(start.mock.calls).toEqual([
      ["start_print", "bust.ctb", undefined, undefined, undefined, undefined],
    ]);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("shows what came last under the same name", async () => {
    const resend = draw();
    expect(await screen.findByText(/34 ml/)).toBeVisible();
    vi.mocked(api.fileDetails).mockResolvedValue({
      ...details,
      resin_volume_ml: 99,
    });
    resend({ ...file, last_modified: file.last_modified + 60 });
    expect(await screen.findByText(/99 ml/)).toBeVisible();
    // The question reads it again too, and nothing starts before that.
    await ask();
    await screen.findByText(/^Takes 99/);
    fireEvent.click(screen.getByRole("button", { name: "Not yet" }));
    vi.mocked(api.fileDetails).mockReturnValue(new Promise(() => {}));
    const start = vi.spyOn(api, "printerCommand").mockResolvedValue();
    await ask();
    fireEvent.click(await yes());
    expect(screen.queryByText(/^Takes/)).toBeNull();
    expect(start).not.toHaveBeenCalled();
  });

  it("does not show what it read before when it can be read no more", async () => {
    draw();
    await ask();
    await screen.findByText(/^Takes 34/);
    fireEvent.click(screen.getByRole("button", { name: "Not yet" }));
    vi.mocked(api.fileDetails).mockRejectedValue(
      new ApiError(500, "The file cannot be read.", "file_unreadable"),
    );
    const dialog = await ask();
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(dialog).not.toHaveTextContent(/Takes|Made for/);
  });

  it("does not say made for the printer where that is not known", async () => {
    draw({ fits: false });
    const dialog = await ask();
    // The settings are there too.
    await waitFor(() => expect(dialog).toHaveTextContent("a full vat"));
    expect(dialog).not.toHaveTextContent("Made for");
  });

  it("says only what is known", async () => {
    draw({ adhesion_check: null }, false);
    const dialog = await ask();
    await waitFor(() =>
      expect(dialog).toHaveTextContent("Takes 34 ml of resin"),
    );
    expect(dialog).not.toHaveTextContent(/Made for|full vat|Pause to check/);
  });

  it("warns first of what does not go", async () => {
    draw({
      misfit: {
        differs: "resolution",
        file: [1440, 2560],
        printer: [4098, 2560],
        sliced_for: "Other",
      },
      fits: false,
      vat_ml: 20,
    });
    const dialog = await ask();
    await yes("Print anyway");
    expect(dialog).toHaveTextContent("it was sliced for Other");
    expect(dialog).toHaveTextContent("more resin than the vat holds (20 ml)");
    expect(dialog).not.toHaveTextContent(/Made for|Takes/);
  });

  it("reads the question out as it opens", async () => {
    draw();
    await ask();
    const notYet = screen.getByRole("button", { name: "Not yet" });
    expect(notYet).toHaveFocus();
    expect(notYet).toHaveAccessibleDescription(/Is the plate empty/);
  });

  it("says that it is still reading while the sensor is slow", async () => {
    vi.spyOn(api, "beforePrint").mockReturnValue(new Promise(() => {}));
    draw();
    await ask();
    await screen.findByText(/Made for/);
    expect(screen.getByText("Reading…")).toBeInTheDocument();
  });

  it("waits for what is known before it can be started", async () => {
    const start = vi.spyOn(api, "printerCommand").mockResolvedValue();
    draw(null);
    await ask();
    fireEvent.click(await yes());
    expect(start).not.toHaveBeenCalled();
  });

  it("asks what to do when it is too cold, and nothing twice", async () => {
    const question: WarmthQuestion = {
      code: "too_cold",
      temperature: { degrees: 17, unit: "°C" },
      from: 22,
      to: 35,
      heats: true,
    };
    const start = vi
      .spyOn(api, "printerCommand")
      .mockRejectedValueOnce(
        new ApiError(
          409,
          "Too cold.",
          "too_cold",
          undefined,
          false,
          undefined,
          undefined,
          question,
        ),
      )
      .mockResolvedValue();
    draw();
    await ask();
    await screen.findByText(/Made for/);
    fireEvent.click(await yes());
    const heat = await yes("Heat, then print");
    // The second of two quick presses was not for what came in between.
    fireEvent.click(heat);
    fireEvent.click(await yes("Print now"));
    expect(start).toHaveBeenCalledTimes(1);
    vi.spyOn(Date, "now").mockReturnValue(Date.now() + 1000);
    fireEvent.click(heat);
    await waitFor(() =>
      expect(start).toHaveBeenLastCalledWith(
        "start_print",
        "bust.ctb",
        undefined,
        "wait",
        undefined,
        undefined,
      ),
    );
  });

  /** Once there was the time to read. */
  const later = () => {
    const now = Date.now();
    vi.spyOn(Date, "now").mockReturnValue(now + 1000);
  };

  const cold: WarmthQuestion = {
    code: "too_cold",
    temperature: { degrees: 17.8, unit: "°C" },
    from: 22,
    to: 35,
    heats: true,
  };

  it("does not take an impatient press for an answer to a question just shown", async () => {
    const start = vi.spyOn(api, "printerCommand").mockResolvedValue();
    let tell: (known: BeforePrint) => void = () => {};
    vi.spyOn(api, "beforePrint").mockReturnValue(
      new Promise((resolve) => (tell = resolve)),
    );
    draw();
    await ask();
    await screen.findByText(/Made for/);
    fireEvent.click(await yes());
    tell({ question: cold });
    fireEvent.click(await yes("Print now"));
    expect(start).not.toHaveBeenCalled();
    later();
    fireEvent.click(await yes("Print now"));
    await waitFor(() => expect(start).toHaveBeenCalledTimes(1));
  });

  it("does not change the question under the reader's eyes", async () => {
    const asked = vi
      .spyOn(api, "beforePrint")
      .mockResolvedValue({ question: null, later: null });
    draw();
    await ask();
    await screen.findByText(/Made for/);
    await waitFor(() => expect(asked).toHaveBeenCalledTimes(1));
    // Back on the page from another one.
    act(() => {
      focusManager.setFocused(false);
      focusManager.setFocused(true);
    });
    await act(() => new Promise((resolve) => setTimeout(resolve, 30)));
    expect(asked).toHaveBeenCalledTimes(1);
    focusManager.setFocused(undefined);
    // The network lost, and found again.
    act(() => {
      onlineManager.setOnline(false);
      onlineManager.setOnline(true);
    });
    await act(() => new Promise((resolve) => setTimeout(resolve, 30)));
    expect(asked).toHaveBeenCalledTimes(1);
  });

  it("knows that it is too cold before it is asked to print", async () => {
    const start = vi.spyOn(api, "printerCommand").mockResolvedValue();
    vi.spyOn(api, "beforePrint").mockResolvedValue({ question: cold });
    draw();
    const dialog = await ask();
    const heat = await yes("Heat, then print");
    expect(dialog).toHaveTextContent("The temperature is 17.8 °C.");
    expect(dialog).toHaveTextContent("below the 22 °C you set");
    // Asked once, of whichever is pressed.
    expect(screen.queryByRole("button", { name: "Yes, print" })).toBeNull();
    await screen.findByText(/Made for/);
    later();
    fireEvent.click(heat);
    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith(
        "The print starts once it is warm enough",
      ),
    );
    expect(start.mock.calls.map((call) => call[3])).toEqual(["wait"]);
  });

  it("says that the resin is stirred once it is warm", async () => {
    vi.spyOn(api, "printerCommand").mockResolvedValue();
    vi.spyOn(api, "beforePrint").mockResolvedValue({
      question: cold,
      stir: { minutes: 10 },
    });
    draw();
    await ask();
    const heat = await yes("Heat, then print");
    await screen.findByText(/Made for/);
    later();
    fireEvent.click(heat);
    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith(
        "Once it is warm enough, the resin is stirred, then the print starts",
      ),
    );
  });

  it("prints at once where that is what is wanted", async () => {
    const start = vi.spyOn(api, "printerCommand").mockResolvedValue();
    vi.spyOn(api, "beforePrint").mockResolvedValue({
      question: { ...cold, heats: false },
    });
    draw();
    await ask();
    await yes("Wait, then print");
    await screen.findByText(/Made for/);
    later();
    fireEvent.click(await yes("Print now"));
    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith("Print started"),
    );
    expect(start.mock.calls.map((call) => call[3])).toEqual(["ignore"]);
  });

  it("turns on the button that was pressed", async () => {
    vi.spyOn(api, "printerCommand").mockReturnValue(new Promise(() => {}));
    vi.spyOn(api, "beforePrint").mockResolvedValue({ question: cold });
    draw();
    await ask();
    await screen.findByText(/Made for/);
    later();
    fireEvent.click(await yes("Print now"));
    const pressed = await yes("Starting…");
    expect(pressed.querySelector(".animate-spin")).not.toBeNull();
    const heat = await yes("Heat, then print");
    expect(heat.querySelector(".animate-spin")).toBeNull();
  });

  it.each([
    ["too hot", { code: "too_hot" as const }, false],
    ["not known", { code: "temperature_unknown" as const }, false],
    ["asked from the Internet", {}, true],
  ])("does not offer to wait: %s", async (_, more, fromInternet) => {
    vi.spyOn(api, "beforePrint").mockResolvedValue({
      question: { ...cold, ...more },
    });
    draw({}, true, fromInternet);
    await ask();
    await yes("Print now");
    expect(screen.queryByRole("button", { name: /then print/ })).toBeNull();
  });

  it("asks about the print that was on the plate last", async () => {
    vi.spyOn(api, "lastPrint").mockResolvedValue({
      filename: "sub/dragon.ctb",
    } as LastPrint);
    draw();
    const dialog = await ask();
    await waitFor(() =>
      expect(dialog).toHaveTextContent(
        "Is the last print (dragon.ctb) taken off the plate, the vat filled",
      ),
    );
    expect(dialog).not.toHaveTextContent("plate empty");
  });

  it("says which resin is in the vat", async () => {
    vi.spyOn(api, "resins").mockResolvedValue({
      resins: [{ name: "Aqua", colour: "#00c8c8" }],
      in_vat: "Aqua",
    });
    draw();
    await ask();
    expect(
      await screen.findByRole("combobox", { name: "Resin in the vat" }),
    ).toBeVisible();
  });

  it.each([true, false])(
    "pauses to check as the settings say (%s), until told otherwise",
    async (setting) => {
      const start = vi
        .spyOn(api, "printerCommand")
        .mockRejectedValue(new ApiError(503, "Silent.", "printer_silent"));
      draw({ adhesion_check: setting });
      await ask();
      const box = await screen.findByRole("checkbox", {
        name: "Pause to check that it holds",
      });
      expect(box).toHaveProperty("checked", setting);
      fireEvent.click(await yes());
      await waitFor(() => expect(start).toHaveBeenCalledTimes(1));
      await yes();
      fireEvent.click(box);
      expect(box).toHaveProperty("checked", !setting);
      fireEvent.click(await yes());
      await waitFor(() => expect(start).toHaveBeenCalledTimes(2));
      expect(start.mock.calls.map((call) => call[2])).toEqual([
        undefined,
        !setting,
      ]);
    },
  );

  it("says why it was not started, and stays", async () => {
    vi.spyOn(api, "printerCommand").mockRejectedValue(
      new ApiError(503, "The printer did not answer.", "printer_not_answering"),
    );
    draw();
    await ask();
    await screen.findByText(/Made for/);
    fireEvent.click(await yes());
    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(
        "The printer did not answer.",
        expect.stringMatching(/^errors\.error-/),
      ),
    );
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("opens the window of the file for the rest", async () => {
    draw();
    fireEvent.click(screen.getByRole("button", { name: "Details" }));
    fireEvent.click(
      await screen.findByRole("button", { name: "More actions" }),
    );
    expect(
      screen.getByRole("button", { name: "Rename or move" }),
    ).toBeVisible();
  });
});
