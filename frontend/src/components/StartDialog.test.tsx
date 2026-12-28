import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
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
