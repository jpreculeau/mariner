import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import {
  onlineManager,
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query";
import { StartDialog } from "./StartDialog";
import { api, type PrintWaits } from "@/lib/api";
import { toast } from "@/components/ui/sonner";

vi.mock("@/components/ui/sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));

const file = {
  filename: "dragon.ctb",
  path: "busts/dragon.ctb",
  can_be_printed: true,
};
const waitsFor = (path: string): PrintWaits => ({
  waiting: {
    id: "one",
    file: path,
    temperature: null,
    from: 22,
    to: 28,
    ends_at: 1_800_000_000,
    heats: true,
    steady_in: null,
  },
  ended: null,
});
const printerIs = (state: string) =>
  vi
    .mocked(api.printStatus)
    .mockResolvedValue({ state, selected_file: "", progress: 0 });

let client: QueryClient;
const onClose = vi.fn();

function show() {
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <StartDialog file={file} onClose={onClose} />
    </QueryClientProvider>,
  );
}
const yes = () => screen.getByRole("button", { name: "Yes, print" });
const canStart = () =>
  waitFor(() => expect(yes()).toHaveAttribute("aria-disabled", "false"));

describe("StartDialog", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.mocked(toast.success).mockClear();
    onClose.mockClear();
    vi.spyOn(api, "fileDetails").mockRejectedValue(new Error("unread"));
    vi.spyOn(api, "beforePrint").mockResolvedValue({
      question: null,
      later: null,
    });
    vi.spyOn(api, "lastPrint").mockResolvedValue(null);
    vi.spyOn(api, "waiting").mockResolvedValue({ waiting: null, ended: null });
    vi.spyOn(api, "printStatus");
    vi.spyOn(api, "printerCommand").mockResolvedValue(undefined);
    printerIs("IDLE");
  });

  it.each([
    ["PRINTING", /print is under way/],
    ["PAUSED", /print is under way/],
    ["CLOSED", /printer does not answer/],
  ])(
    "starts nothing while the printer is %s, and says why",
    async (state, why) => {
      printerIs(state);
      show();
      expect(await screen.findByText(why)).toBeVisible();
      await waitFor(() => expect(screen.queryByText("Reading…")).toBeNull());
      expect(yes()).toHaveAttribute("aria-disabled", "true");
      fireEvent.click(yes());
      expect(api.printerCommand).not.toHaveBeenCalled();

      // Once the printer can print, so does the question left open.
      printerIs("IDLE");
      await client.invalidateQueries({ queryKey: ["printStatus"] });
      await canStart();
      expect(screen.queryByText(why)).toBeNull();
      fireEvent.click(yes());
      await waitFor(() => expect(onClose).toHaveBeenCalled());
      expect(api.printerCommand).toHaveBeenCalledTimes(1);
    },
  );

  it("does not take the print it starts for another one", async () => {
    let done = () => {};
    vi.mocked(api.printerCommand).mockReturnValue(
      new Promise<void>((resolve) => (done = resolve)),
    );
    show();
    await canStart();
    fireEvent.click(yes());
    printerIs("PRINTING");
    await client.invalidateQueries({ queryKey: ["printStatus"] });
    expect(screen.queryByText(/print is under way/)).toBeNull();
    done();
    await waitFor(() => expect(onClose).toHaveBeenCalled());
  });

  it("says that the print that waits gives way to this one", async () => {
    vi.mocked(api.waiting).mockResolvedValue(waitsFor("busts/orc.ctb"));
    show();
    expect(
      await screen.findByText(/^orc\.ctb is waiting to be started/),
    ).toBeVisible();
    await canStart();
  });

  it("says when it is this very file that waits", async () => {
    vi.mocked(api.waiting).mockResolvedValue(waitsFor(file.path));
    show();
    expect(await screen.findByText(/^This file is waiting/)).toBeVisible();
    await canStart();
  });

  it.each([
    [600, "less than an hour"],
    [5.9 * 3600, "5\u00a0h"],
    [3.5 * 86400, "3\u00a0days"],
  ])("says how long the resin has stood: %d s", async (rested_secs, said) => {
    vi.mocked(api.beforePrint).mockResolvedValue({
      question: null,
      later: null,
      stir: { minutes: 0, setting_minutes: 10, rested_secs },
    });
    show();
    const box = await screen.findByLabelText("Stir the resin first");
    expect(box).not.toBeChecked();
    expect(box).toHaveAccessibleDescription(
      expect.stringContaining(`It has stood for ${said}.`),
    );
    // Ticked by hand, for as long as the settings say.
    fireEvent.click(box);
    await canStart();
    fireEvent.click(yes());
    await waitFor(() => expect(api.printerCommand).toHaveBeenCalled());
    expect(vi.mocked(api.printerCommand).mock.lastCall?.[5]).toBe(10);
  });

  it("ticks the box where it is not known how long it has stood", async () => {
    vi.mocked(api.beforePrint).mockResolvedValue({
      question: null,
      later: null,
      stir: { minutes: 5, setting_minutes: 5, rested_secs: null },
    });
    show();
    const box = await screen.findByLabelText("Stir the resin first");
    expect(box).toBeChecked();
    expect(screen.queryByText(/has stood/)).toBeNull();
  });

  it("starts nothing while the resin is stirred for another print", async () => {
    const waits = waitsFor("busts/orc.ctb");
    vi.mocked(api.waiting).mockResolvedValue({
      ...waits,
      waiting: { ...waits.waiting!, stir: 5, stirring: true },
    });
    show();
    expect(
      await screen.findByText(/^The plate is already moving/),
    ).toBeVisible();
    await waitFor(() => expect(screen.queryByText("Reading…")).toBeNull());
    fireEvent.click(yes());
    expect(api.printerCommand).not.toHaveBeenCalled();
  });

  it("starts nothing without knowing what comes before the print", async () => {
    vi.mocked(api.beforePrint).mockRejectedValueOnce(new Error("silent"));
    show();
    const again = await screen.findByRole("button", { name: "Try again" });
    await waitFor(() => expect(screen.queryByText("Reading…")).toBeNull());
    expect(yes()).toHaveAttribute("aria-disabled", "true");
    fireEvent.click(yes());
    expect(api.printerCommand).not.toHaveBeenCalled();
    fireEvent.click(again);
    await canStart();
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  });

  it("starts nothing either while the browser says it is offline", async () => {
    vi.mocked(api.beforePrint).mockRejectedValueOnce(new Error("silent"));
    show();
    const again = await screen.findByRole("button", { name: "Try again" });
    await waitFor(() => expect(screen.queryByText("Reading…")).toBeNull());
    act(() => onlineManager.setOnline(false));
    try {
      fireEvent.click(again);
      await waitFor(() =>
        expect(screen.queryByRole("button", { name: "Try again" })).toBeNull(),
      );
      expect(yes()).toHaveAttribute("aria-disabled", "true");
      fireEvent.click(yes());
      expect(api.printerCommand).not.toHaveBeenCalled();
    } finally {
      act(() => onlineManager.setOnline(true));
    }
    await canStart();
  });

  it("starts nothing while a file is on its way to the printer", async () => {
    vi.mocked(api.waiting).mockResolvedValue({
      waiting: null,
      sending: { id: "one", file: "busts/orc.ctb", sent: 1, size: 2 },
      ended: null,
    });
    show();
    expect(await screen.findByText(/print is under way/)).toBeVisible();
    expect(yes()).toHaveAttribute("aria-disabled", "true");
  });

  it("offers to wait for the warmth, unless another print waits already", async () => {
    vi.mocked(api.beforePrint).mockResolvedValue({
      question: {
        code: "too_cold",
        temperature: { degrees: 19, unit: "°C" },
        from: 22,
        to: 28,
        heats: true,
      },
    });
    show();
    expect(
      await screen.findByRole("button", { name: "Heat, then print" }),
    ).toBeVisible();

    cleanup();
    vi.mocked(api.waiting).mockResolvedValue(waitsFor("busts/orc.ctb"));
    show();
    expect(await screen.findByText(/^orc\.ctb is waiting/)).toBeVisible();
    await waitFor(() => expect(screen.queryByText("Reading…")).toBeNull());
    // Cold, it is not what is put forward.
    expect(screen.getByRole("button", { name: "Print now" })).toHaveClass(
      "bg-secondary",
    );
    expect(
      screen.queryByRole("button", { name: "Heat, then print" }),
    ).toBeNull();
  });
});
