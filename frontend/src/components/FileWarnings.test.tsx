import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, render, screen, waitFor } from "@testing-library/react";
import {
  focusManager,
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { FileDetailDialog } from "./FileDetailDialog";
import { FileWarnings } from "./FileWarnings";
import { ReceivedFile } from "./ReceivedFile";
import { StartDialog } from "./StartDialog";
import { api, ApiError, type FileDetailsResponse } from "@/lib/api";
import { I18nContext, i18nFor } from "@/lib/i18n/core";

const file = {
  filename: "bust.ctb",
  path: "bust.ctb",
  can_be_printed: true,
  print_time_secs: 7200,
  last_modified: 1_790_000_000,
};
const fine: FileDetailsResponse = {
  filename: "bust.ctb",
  path: "bust.ctb",
  bed_size_mm: [196, 122, 210],
  height_mm: 212.5,
  layer_count: 4250,
  layer_height_mm: 0.05,
  resolution: [4098, 2560],
  print_time_secs: 7200,
  resin_volume_ml: 34,
  resin_weight_g: null,
  resin_cost: null,
  resin_currency: null,
  misfit: null,
  prints: null,
  vat_ml: null,
  adhesion_check: null,
  too_tall_mm: null,
  inside: { done: true, found: null, layer: null },
};
const waits = { done: false, found: null, layer: null };
const damaged = { done: true, found: "damaged" as const, layer: 1200 };

describe("what is to be seen about a file", () => {
  const draw = (more: Partial<FileDetailsResponse>) =>
    render(<FileWarnings details={{ ...fine, ...more }} />).container;

  it.each([
    ["is found", {}],
    ["is known yet", { inside: waits }],
  ])("says nothing where nothing %s", (_, more) => {
    expect(draw(more)).toBeEmptyDOMElement();
  });

  it("says that it is too tall", () => {
    expect(draw({ too_tall_mm: 210 })).toHaveTextContent(
      /taller than the printer goesIt is 212\.5\smm tall; this printer goes up to 210\.0\smm/,
    );
  });

  it.each([
    [damaged, "This file seems to be damaged, at layer 1,200"],
    [{ ...damaged, layer: null }, "This file seems to be damaged"],
    [
      { done: true, found: "empty_layer" as const, layer: 7 },
      "Layer 7 of this file is empty",
    ],
    [
      { done: true, found: "empty_layer" as const, layer: null },
      "This file has an empty layer",
    ],
  ])("says what was found inside: %j", (inside, title) => {
    draw({ inside });
    expect(screen.getByText(title)).toBeVisible();
  });

  it("says all there is, in French too", () => {
    render(
      <I18nContext.Provider value={i18nFor("fr", () => {})}>
        <FileWarnings
          details={{
            ...fine,
            misfit: {
              differs: "size",
              file: [100, 60],
              printer: [196, 122],
              sliced_for: null,
            },
            too_tall_mm: 210,
            vat_ml: 20,
            inside: damaged,
          }}
        />
      </I18nContext.Provider>,
    );
    for (const said of [
      /prévu pour une autre imprimante$/,
      /trop haute pour l'imprimante$/,
      /semble abîmé, à la couche 1.200$/,
      /plus de résine que la cuve/,
    ]) {
      expect(screen.getByText(said)).toBeVisible();
    }
  });
});

describe("a file that is still to be gone through", () => {
  const never = () => {};
  const shown = {
    received: <ReceivedFile file={file} onPrint={never} onDetails={never} />,
    start: <StartDialog file={file} onClose={never} />,
    details: <FileDetailDialog file={file} open onOpenChange={never} />,
    closed: <FileDetailDialog file={file} open={false} onOpenChange={never} />,
  };
  const read = () => vi.mocked(api.fileDetails);
  let client: QueryClient;
  const page = (what: keyof typeof shown) => (
    <QueryClientProvider client={client}>
      <MemoryRouter>{shown[what]}</MemoryRouter>
    </QueryClientProvider>
  );
  const later = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

  beforeEach(() => {
    vi.restoreAllMocks();
    vi.useFakeTimers({ shouldAdvanceTime: true });
    client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    vi.spyOn(api, "fileDetails").mockResolvedValue({ ...fine, inside: waits });
    vi.spyOn(api, "beforePrint").mockResolvedValue({
      question: null,
      later: null,
    });
    vi.spyOn(api, "lastPrint").mockResolvedValue(null);
    vi.spyOn(api, "waiting").mockResolvedValue({ waiting: null, ended: null });
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it.each(["received", "start", "details"] as const)(
    "is asked about until it was: %s",
    async (what) => {
      render(page(what));
      await waitFor(() => expect(read()).toHaveBeenCalledTimes(1));
      await later(5100);
      expect(read()).toHaveBeenCalledTimes(2);
      expect(screen.queryByText(/seems to be damaged/)).toBeNull();
      read().mockResolvedValue({ ...fine, inside: damaged });
      await later(5100);
      const said = await screen.findByText(/seems to be damaged/);
      expect(said.closest('[role="status"]')).not.toBeNull();
      expect(read()).toHaveBeenCalledTimes(3);
      await later(15_000);
      expect(read()).toHaveBeenCalledTimes(3);
    },
  );

  it("is said to be so with its details alone", async () => {
    const { rerender } = render(page("received"));
    await later(100);
    expect(screen.queryByText(/^Not yet checked/)).toBeNull();
    rerender(page("start"));
    await screen.findByText(/^Takes 34/);
    expect(screen.queryByText(/^Not yet checked/)).toBeNull();
    rerender(page("details"));
    expect(await screen.findByText(/^Not yet checked/)).toBeVisible();
    read().mockResolvedValue(fine);
    await later(5100);
    // Nothing was found, which is not said to be all well.
    await waitFor(() =>
      expect(screen.queryByText(/^Not yet checked/)).toBeNull(),
    );
  });

  it("is asked about no more once closed, nor behind another window", async () => {
    const { rerender } = render(page("details"));
    await screen.findByText(/^Not yet checked/);
    act(() => focusManager.setFocused(false));
    await later(11_000);
    expect(read()).toHaveBeenCalledTimes(1);
    rerender(page("closed"));
    act(() => focusManager.setFocused(true));
    await later(11_000);
    expect(read()).toHaveBeenCalledTimes(1);
  });

  it("keeps its picture, and its details when one asking fails", async () => {
    render(page("details"));
    const src = () => screen.getByRole("img").getAttribute("src");
    await screen.findByRole("img");
    const before = src();
    await later(5100);
    expect(src()).toBe(before);
    read().mockRejectedValueOnce(new ApiError(0, "Unreachable.", "network"));
    await later(5000);
    expect(src()).toBe(before);
    // Another file took its place.
    read().mockResolvedValue({ ...fine, layer_count: 12 });
    await later(5100);
    await waitFor(() => expect(src()).not.toBe(before));
  });
});
