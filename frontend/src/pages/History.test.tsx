import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import {
  act,
  render,
  screen,
  fireEvent,
  waitFor,
  within,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import History from "./History";
import { api, ApiError, type LastPrint, type PrintHistory } from "@/lib/api";
import { LANGUAGE_KEY, LanguageProvider } from "@/lib/i18n";

const dragon: LastPrint = {
  filename: "dragon.ctb",
  outcome: "completed",
  begin_time: new Date(2026, 11, 24, 14, 32).getTime() / 1000,
  end_time: new Date(2026, 11, 24, 16, 32).getTime() / 1000,
  duration_secs: 7200,
  layers_printed: 2140,
  layer_count: 2140,
  resin_volume_ml: 42.5,
  resin_weight_g: 51,
  resin_cost: 1.8,
  resin_currency: "EUR",
  temperature: null,
  timelapse: null,
  file_gone: false,
};

const lost: LastPrint = {
  ...dragon,
  filename: "lost.ctb",
  file_gone: true,
  outcome: "unknown",
  duration_secs: null,
  layers_printed: 12,
  resin_volume_ml: null,
  resin_weight_g: null,
  resin_cost: null,
  resin_currency: null,
};

const kept: PrintHistory = {
  kept_at_most: 50,
  prints: [lost, dragon],
  totals: {
    completed: 1,
    stopped: 0,
    unknown: 1,
    duration_secs: 7200,
    resin_volume_ml: 42.5,
    resin_weight_g: 51,
    resin_cost: 1.8,
    resin_currency: "EUR",
  },
};

const nothing: PrintHistory["totals"] = {
  completed: 0,
  stopped: 0,
  unknown: 0,
  duration_secs: null,
  resin_volume_ml: null,
  resin_weight_g: null,
  resin_cost: null,
  resin_currency: null,
};

function renderHistory(
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } }),
) {
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <LanguageProvider>
          <main id="content" tabIndex={-1}>
            <History />
          </main>
        </LanguageProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("History", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
    vi.spyOn(api, "printStatus").mockResolvedValue({
      state: "IDLE",
      selected_file: "",
      progress: 0,
    });
  });
  afterEach(() => vi.useRealTimers());

  it("says which files are no longer there", async () => {
    vi.spyOn(api, "printHistory").mockResolvedValue(kept);
    renderHistory();
    const gone = await screen.findByText("The file is no longer there.");
    expect(gone.closest("li")).toHaveTextContent("lost.ctb");
  });

  it("shows a print that was stopped as far as it went", async () => {
    vi.spyOn(api, "printHistory").mockResolvedValue({
      ...kept,
      prints: [
        { ...dragon, outcome: "stopped", layers_printed: 535 },
        { ...dragon, outcome: "stopped", layer_count: 0 },
        dragon,
      ],
    });
    const { container } = renderHistory();
    await screen.findAllByRole("listitem");
    const reached = container.querySelectorAll("[data-reached]");
    expect(reached).toHaveLength(1);
    // The other picture under it, whole and grey.
    const [whole, printed] = reached[0].parentElement!.querySelectorAll("img");
    expect(printed).toBe(reached[0]);
    fireEvent.load(whole);
    // A quarter of its layers: the rest of the picture is left grey.
    expect(printed).toHaveAttribute("data-reached", "0.750");
    // An icon when the file has no picture.
    fireEvent.error(whole);
    expect(container.querySelector("[data-reached]")).toBeNull();
  });

  it("lists the prints, newest first, with what is known of each", async () => {
    vi.spyOn(api, "printHistory").mockResolvedValue(kept);
    renderHistory();
    const list = await screen.findByRole("list", { name: "Prints" });
    const rows = within(list).getAllByRole("listitem");
    expect(rows).toHaveLength(2);
    expect(rows[0]).toHaveTextContent("lost.ctb");
    expect(rows[0]).toHaveTextContent("Outcome unknown");
    expect(rows[0]).not.toHaveTextContent("Layers");
    expect(rows[1]).toHaveTextContent("dragon.ctb");
    // When, on the line itself: the same file may be there several times.
    expect(rows[1].querySelector("summary")).toHaveTextContent(
      "Completed · Dec 24, 2026 · 2h 0m",
    );
    expect(rows[1]).toHaveTextContent(/24.*2026.*(14:32|2:32)/);
    expect(rows[1]).toHaveTextContent("2h 0m");
    expect(rows[1]).toHaveTextContent("2,140 / 2,140");
    expect(rows[1]).toHaveTextContent("€1.80");
  });

  it("adds the prints up, and says what is not counted", async () => {
    vi.spyOn(api, "printHistory").mockResolvedValue(kept);
    renderHistory();
    const totals = await screen.findByRole("region", { name: "Totals" });
    // An outcome no print had is left out.
    expect(totals).toHaveTextContent("Completed: 1 · Outcome unknown: 1");
    expect(totals).not.toHaveTextContent("Stopped");
    expect(totals).toHaveTextContent("€1.80");
    expect(totals).toHaveTextContent(
      "The resin of 1 print is not known: it is not counted.",
    );
    expect(screen.getByText("The latest prints, 50 at most.")).toBeVisible();
  });

  it("says nothing of what is not counted when all of it is", async () => {
    vi.spyOn(api, "printHistory").mockResolvedValue({
      ...kept,
      prints: [dragon],
    });
    renderHistory();
    await screen.findByText("dragon.ctb");
    expect(screen.queryByText(/not counted/)).toBeNull();
  });

  it("opens a print on the rest, and prints it again after asking", async () => {
    vi.spyOn(api, "printHistory").mockResolvedValue(kept);
    vi.spyOn(api, "fileDetails").mockReturnValue(new Promise(() => {}));
    const start = vi.spyOn(api, "printerCommand").mockResolvedValue();
    renderHistory();
    const name = await screen.findByText("dragon.ctb");
    const line = name.closest("details")!;
    expect(line).not.toHaveAttribute("open");
    expect(within(line).getByText("Layers")).not.toBeVisible();
    fireEvent.click(name);
    expect(within(line).getByText("Layers")).toBeVisible();
    fireEvent.click(within(line).getByRole("button", { name: "Print again" }));
    expect(
      await screen.findByRole("dialog", { name: "Print dragon.ctb?" }),
    ).toBeVisible();
    expect(start).not.toHaveBeenCalled();
    // Not of a file that is gone.
    const lost = screen.getByText("lost.ctb").closest("details")!;
    fireEvent.click(screen.getByText("lost.ctb"));
    expect(within(lost).queryByRole("button")).toBeNull();
  });

  it("says that there is no print yet", async () => {
    vi.spyOn(api, "printHistory").mockResolvedValue({
      kept_at_most: 50,
      prints: [],
      totals: nothing,
    });
    renderHistory();
    expect(
      await screen.findByRole("heading", { name: "No print yet" }),
    ).toBeVisible();
    expect(screen.queryByRole("region", { name: "Totals" })).toBeNull();
  });

  it("says that no history is kept where the settings say so", async () => {
    vi.spyOn(api, "printHistory").mockResolvedValue({
      kept_at_most: 0,
      prints: [],
      totals: nothing,
    });
    renderHistory();
    expect(
      await screen.findByRole("heading", { name: "No history is kept" }),
    ).toBeVisible();
    expect(screen.queryByText(/at most/)).toBeNull();
  });

  it("can be asked again when it could not be read", async () => {
    const asked = vi
      .spyOn(api, "printHistory")
      .mockRejectedValueOnce(new ApiError(500, "boom"))
      .mockResolvedValue(kept);
    renderHistory();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The history could not be read",
    );
    const again = screen.getByRole("button", { name: "Try again" });
    again.focus();
    fireEvent.click(again);
    await screen.findByText("dragon.ctb");
    expect(asked).toHaveBeenCalledTimes(2);
    // The button went: focus is given a place.
    await waitFor(() => expect(screen.getByRole("main")).toHaveFocus());
  });

  it("stays when asking again fails", async () => {
    vi.spyOn(api, "printHistory")
      .mockResolvedValueOnce(kept)
      .mockRejectedValue(new ApiError(500, "boom"));
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    renderHistory(client);
    await screen.findByText("dragon.ctb");
    await act(async () => {
      await client.refetchQueries();
      // Time for the page to be drawn again.
      await new Promise((done) => setTimeout(done, 20));
    });
    expect(client.getQueryState(["history"])?.status).toBe("error");
    expect(screen.getByText("dragon.ctb")).toBeVisible();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("asks again each minute, but not from under the button", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const asked = vi
      .spyOn(api, "printHistory")
      .mockRejectedValueOnce(new ApiError(500, "boom"))
      .mockResolvedValue(kept);
    renderHistory();
    const again = await screen.findByRole("button", { name: "Try again" });
    again.focus();
    await act(() => vi.advanceTimersByTimeAsync(61_000));
    expect(asked).toHaveBeenCalledTimes(1);
    expect(again).toHaveFocus();
    fireEvent.click(again);
    await screen.findByText("dragon.ctb");
    await act(() => vi.advanceTimersByTimeAsync(61_000));
    expect(asked).toHaveBeenCalledTimes(3);
  });

  it("does not take a missing price for a missing resin", async () => {
    const free = { ...dragon, resin_cost: null, resin_currency: null };
    vi.spyOn(api, "printHistory").mockResolvedValue({
      ...kept,
      prints: [free],
    });
    renderHistory();
    await screen.findByText("dragon.ctb");
    expect(screen.queryByText(/not counted/)).toBeNull();
    expect(document.title).toContain("History");
  });

  it("is read in French", async () => {
    localStorage.setItem(LANGUAGE_KEY, "fr");
    vi.spyOn(api, "printHistory").mockResolvedValue(kept);
    renderHistory();
    const totals = await screen.findByRole("region", { name: "Totaux" });
    expect(totals).toHaveTextContent("Terminées : 1 · Issue inconnue : 1");
    expect(totals).toHaveTextContent("1,80");
  });
});
