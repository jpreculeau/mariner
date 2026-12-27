import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { AccessContext, type AccessState } from "@/lib/access";
import { FileDetailDialog } from "./FileDetailDialog";
import { ReceivedFile } from "./ReceivedFile";
import { StartDialog } from "./StartDialog";
import { toast } from "@/components/ui/sonner";
import {
  api,
  ApiError,
  type FileDetailsResponse,
  type FileEntry,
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

function draw(more: Partial<FileDetailsResponse> | null = {}, printer = true) {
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
      <AccessContext.Provider value={{ fromInternet: false } as AccessState}>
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
  });

  it("is shown with what it takes", async () => {
    draw();
    expect(screen.getByRole("heading", { name: "bust.ctb" })).toBeVisible();
    expect(screen.getByText(/^Received at/)).toBeVisible();
    expect(await screen.findByText("34.0 ml")).toBeVisible();
    expect(screen.getByText("Would end around")).toBeVisible();
  });

  it("is printed only once it was said that the printer is ready", async () => {
    const start = vi.spyOn(api, "printerCommand").mockResolvedValue();
    draw();
    const dialog = await ask();
    for (const known of [
      "Print bust.ctb?",
      "Made for your printer (ELEGOO Saturn S)",
      "Takes 34.0 ml of resin: a full vat holds enough",
      "21.4 °C",
      "Would end around",
      "Will pause to check",
      "Is the plate empty, and the vat filled?",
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
      ["start_print", "bust.ctb", undefined, undefined],
    ]);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("shows what came last under the same name", async () => {
    const resend = draw();
    expect(await screen.findByText("34.0 ml")).toBeVisible();
    vi.mocked(api.fileDetails).mockResolvedValue({
      ...details,
      resin_volume_ml: 99,
    });
    resend({ ...file, last_modified: file.last_modified + 60 });
    expect(await screen.findByText("99.0 ml")).toBeVisible();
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
      expect(dialog).toHaveTextContent("Takes 34.0 ml of resin"),
    );
    expect(dialog).not.toHaveTextContent(/Made for|full vat|Will pause/);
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
    await yes("Start print anyway");
    expect(dialog).toHaveTextContent("it was sliced for Other");
    expect(dialog).toHaveTextContent("more resin than the vat holds (20 ml)");
    expect(dialog).not.toHaveTextContent(/Made for|Takes/);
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
    // The plate and the vat were seen to already.
    expect(screen.queryByText(/is the plate clear/)).toBeNull();
    fireEvent.click(heat);
    await waitFor(() =>
      expect(start).toHaveBeenLastCalledWith(
        "start_print",
        "bust.ctb",
        undefined,
        "wait",
      ),
    );
  });

  it("says why it was not started, and stays", async () => {
    vi.spyOn(api, "printerCommand").mockRejectedValue(
      new ApiError(503, "The printer did not answer.", "printer_not_answering"),
    );
    draw();
    await ask();
    await screen.findByText(/Made for/);
    fireEvent.click(await yes());
    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith("The printer did not answer."),
    );
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("opens the window of the file for the rest", async () => {
    draw();
    fireEvent.click(screen.getByRole("button", { name: "Details" }));
    expect(
      await screen.findByRole("button", { name: "Rename or move" }),
    ).toBeVisible();
  });
});
