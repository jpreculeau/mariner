import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { TidyDialog } from "./TidyDialog";
import { api, ApiError, type Tidying } from "@/lib/api";
import { toast } from "@/components/ui/sonner";
import { TIDYING } from "@/lib/prints";

vi.mock("@/components/ui/sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));

const MB = 1024 * 1024;
const DAY = Date.UTC(2026, 2, 14, 12, 0, 0) / 1000;

const said: Tidying = {
  free_bytes: 50 * MB,
  total_bytes: 1000 * MB,
  is_short: true,
  short_by_bytes: 50 * MB,
  files: [
    {
      path: "old/rook.ctb",
      version: "v-old/rook",
      size_bytes: 30 * MB,
      last_end_time: DAY,
      prints: 1,
    },
    {
      path: "bust.ctb",
      version: "v-bust",
      size_bytes: 40 * MB,
      last_end_time: DAY,
      prints: 3,
    },
    {
      path: "key.ctb",
      version: "v-key",
      size_bytes: 10 * MB,
      last_end_time: DAY,
      prints: 1,
    },
  ],
};

const silent = () =>
  new ApiError(409, "No answer.", "printer_not_answering", undefined, true);

function show(known?: Tidying) {
  const onOpenChange = vi.fn();
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  if (known) client.setQueryData(TIDYING, known, { updatedAt: 1 });
  const drawn = (open: boolean) => (
    <QueryClientProvider client={client}>
      <TidyDialog open={open} onOpenChange={onOpenChange} />
    </QueryClientProvider>
  );
  const { rerender } = render(drawn(true));
  return {
    client,
    onOpenChange,
    close: () => rerender(drawn(false)),
    reopen: () => rerender(drawn(true)),
  };
}

const box = (name: RegExp) => screen.getByRole("checkbox", { name });
const press = (name: string | RegExp) =>
  fireEvent.click(screen.getByRole("button", { name }));

describe("TidyDialog", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.mocked(toast.success).mockClear();
    vi.mocked(toast.error).mockClear();
    vi.spyOn(api, "tidying").mockResolvedValue(structuredClone(said));
  });

  it("ticks from the oldest until there is room enough", async () => {
    show();
    expect(await screen.findByText("bust.ctb")).toBeInTheDocument();
    expect(box(/rook/)).toBeChecked();
    expect(box(/bust/)).toBeChecked();
    expect(box(/key/)).not.toBeChecked();
    expect(box(/bust/)).toHaveAccessibleName(
      /40\.0\sMB · Last on Mar 14, 2026 · 3\stimes/,
    );
    expect(
      screen.getByText(/This frees 70\.0\sMB: 120\.0\sMB would then be free/),
    ).toBeInTheDocument();
    fireEvent.click(box(/rook/));
    expect(
      screen.getByRole("button", { name: "Remove 1 file" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/cannot be recovered/)).toBeInTheDocument();
  });

  it("ticks nothing where there is room, and removes nothing then", async () => {
    vi.mocked(api.tidying).mockResolvedValue({
      ...said,
      is_short: false,
      short_by_bytes: 0,
    });
    const remove = vi.spyOn(api, "deleteFile").mockResolvedValue();
    show();
    await screen.findByText("bust.ctb");
    for (const one of screen.getAllByRole("checkbox"))
      expect(one).not.toBeChecked();
    press("Remove files");
    expect(remove).not.toHaveBeenCalled();
  });

  it("puts the way out before the removal", async () => {
    show();
    await screen.findByText("bust.ctb");
    const names = screen
      .getAllByRole("button")
      .map((button) => button.textContent);
    expect(names.indexOf("Cancel")).toBeLessThan(
      names.indexOf("Remove 2 files"),
    );
  });

  it("removes those ticked, one by one, and says how many", async () => {
    const remove = vi.spyOn(api, "deleteFile").mockResolvedValue();
    const { onOpenChange } = show();
    await screen.findByText("bust.ctb");
    press("Remove 2 files");
    await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
    expect(remove.mock.calls.map(([path]) => path)).toEqual([
      "old/rook.ctb",
      "bust.ctb",
    ]);
    expect(toast.success).toHaveBeenCalledWith(
      "2 files removed: 70.0\u00a0MB freed.",
    );
  });

  it("says which could not be removed, and why", async () => {
    vi.spyOn(api, "deleteFile").mockImplementation(async (path) => {
      if (path === "old/rook.ctb")
        throw new ApiError(409, "It is being printed.", "file_in_use");
      vi.mocked(api.tidying).mockResolvedValue({
        ...said,
        files: said.files.filter((file) => file.path !== path),
      });
    });
    const { onOpenChange } = show();
    await screen.findByText("bust.ctb");
    press("Remove 2 files");
    const told = await screen.findByText(/1 file removed: 40\.0\sMB freed/);
    const region = within(told.closest('[role="status"]') as HTMLElement);
    expect(region.getByText("old/rook.ctb")).toBeInTheDocument();
    expect(region.getByText(/It is being printed/)).toBeInTheDocument();
    expect(onOpenChange).not.toHaveBeenCalled();
    await waitFor(() =>
      expect(screen.queryByRole("checkbox", { name: /bust/ })).toBeNull(),
    );
    expect(box(/rook/)).toBeChecked();
    expect(box(/key/)).not.toBeChecked();
  });

  it("asks once where the printer does not answer", async () => {
    const remove = vi
      .spyOn(api, "deleteFile")
      .mockImplementation(async (_path, options) => {
        if (!options?.ignoreUnreachablePrinter) throw silent();
      });
    const { onOpenChange } = show();
    await screen.findByText("bust.ctb");
    press("Remove 2 files");
    expect(
      await screen.findByText(/counts for all the files/),
    ).toBeInTheDocument();
    expect(remove).toHaveBeenCalledTimes(1);
    press("Delete anyway");
    await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
    expect(remove.mock.calls.slice(1)).toEqual([
      [
        "old/rook.ctb",
        { ignoreUnreachablePrinter: true, version: "v-old/rook" },
      ],
      ["bust.ctb", { ignoreUnreachablePrinter: true, version: "v-bust" }],
    ]);
  });

  it("removes nothing when that question is answered no", async () => {
    const remove = vi.spyOn(api, "deleteFile").mockRejectedValue(silent());
    show();
    await screen.findByText("bust.ctb");
    press("Remove 2 files");
    await screen.findByText(/counts for all the files/);
    press("Cancel");
    await waitFor(() =>
      expect(screen.queryByText(/counts for all the files/)).toBeNull(),
    );
    expect(remove).toHaveBeenCalledTimes(1);
    expect(box(/rook/)).toBeChecked();
    expect(toast.success).not.toHaveBeenCalled();
  });

  it("spares what is left once it is closed, even if opened again", async () => {
    let done = () => {};
    const remove = vi
      .spyOn(api, "deleteFile")
      .mockImplementation(() => new Promise((resolve) => (done = resolve)));
    const { onOpenChange, close, reopen } = show();
    await screen.findByText("bust.ctb");
    press("Remove 2 files");
    expect(await screen.findByText("Removing 1 of 2…")).toBeInTheDocument();
    press("Stop");
    expect(onOpenChange).toHaveBeenCalledWith(false);
    close();
    reopen();
    await act(async () => done());
    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith(
        "1 file removed: 30.0\u00a0MB freed.",
      ),
    );
    expect(remove).toHaveBeenCalledTimes(1);
  });

  it("does not go on once Meepearl cannot be reached", async () => {
    const remove = vi
      .spyOn(api, "deleteFile")
      .mockRejectedValue(new ApiError(0, "", "network"));
    show();
    await screen.findByText("bust.ctb");
    press("Remove 2 files");
    expect(await screen.findByText("No file was removed.")).toBeInTheDocument();
    expect(remove).toHaveBeenCalledTimes(1);
    expect(box(/bust/)).toBeChecked();
  });

  it("says so where nothing was printed", async () => {
    vi.mocked(api.tidying).mockResolvedValue({ ...said, files: [] });
    show();
    expect(
      await screen.findByText(/no file here that was printed to its end/),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Remove/ })).toBeNull();
  });

  it("shows nothing of what was read before it opened", async () => {
    let answer = (_: Tidying) => {};
    vi.mocked(api.tidying).mockImplementation(
      () => new Promise((resolve) => (answer = resolve)),
    );
    show(said);
    expect(screen.getByText("Loading files…")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Remove/ })).toBeNull();
    await act(async () => answer({ ...said, files: said.files.slice(1) }));
    expect(await screen.findByText("bust.ctb")).toBeInTheDocument();
    expect(screen.queryByText("old/rook.ctb")).toBeNull();
  });

  it("ticks no other file by itself when the list changes", async () => {
    const { client } = show();
    await screen.findByText("bust.ctb");
    vi.mocked(api.tidying).mockResolvedValue({
      ...said,
      files: said.files.slice(1),
    });
    await act(() => client.invalidateQueries({ queryKey: TIDYING }));
    await waitFor(() => expect(screen.queryByText("old/rook.ctb")).toBeNull());
    expect(box(/bust/)).toBeChecked();
    expect(box(/key/)).not.toBeChecked();
    expect(
      screen.getByRole("button", { name: "Remove 1 file" }),
    ).toBeInTheDocument();
  });

  it("says what could not be removed before it was stopped, too", async () => {
    let fail = (_: Error) => {};
    vi.spyOn(api, "deleteFile").mockImplementation(
      () => new Promise((_, reject) => (fail = reject)),
    );
    const { close } = show();
    await screen.findByText("bust.ctb");
    press("Remove 2 files");
    await screen.findByText("Removing 1 of 2…");
    close();
    await act(async () => fail(new ApiError(409, "In use.", "file_in_use")));
    expect(toast.error).toHaveBeenCalledWith(
      "No file was removed. Could not be removed: old/rook.ctb",
      "errors.error-file_in_use",
    );
    expect(toast.success).not.toHaveBeenCalled();
  });

  it("says once that the list cannot be read, and does not ask again", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const asked = vi
        .spyOn(api, "tidying")
        .mockRejectedValue(new ApiError(500, "No.", "unexpected"));
      show();
      expect(await screen.findByRole("alert")).toBeInTheDocument();
      await act(() => vi.advanceTimersByTimeAsync(35_000));
      expect(asked).toHaveBeenCalledTimes(1);
      expect(screen.getByRole("alert")).toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });
});
