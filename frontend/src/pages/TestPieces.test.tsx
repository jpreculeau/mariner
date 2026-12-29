import { existsSync } from "node:fs";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { toast } from "@/components/ui/sonner";
import { api } from "@/lib/api";
import { helpHere } from "@/lib/help";
import { slicedRooks, testPieces } from "@/lib/test-pieces";
import { UploadsContext, type Uploads } from "@/lib/uploads";
import TestPieces from "./TestPieces";

vi.mock("@/lib/api", async (original) => ({
  ...(await original<typeof import("@/lib/api")>()),
  api: { settings: vi.fn() },
}));
const status = vi.hoisted(() => ({ only_watched: false }));
vi.mock("@/hooks/use-print-status", () => ({
  usePrintStatus: () => ({ data: status }),
}));
vi.mock("@/components/ui/sonner", () => ({ toast: { error: vi.fn() } }));

const enqueue = vi.fn();

function open(brand?: string, model?: string, busy = false) {
  vi.mocked(api.settings).mockResolvedValue({
    settings: { printer_profile: model ? { brand, model } : null },
  } as Awaited<ReturnType<typeof api.settings>>);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <UploadsContext.Provider value={{ busy, enqueue } as unknown as Uploads}>
        <MemoryRouter>
          <TestPieces />
        </MemoryRouter>
      </UploadsContext.Provider>
    </QueryClientProvider>,
  );
}

describe("the rook, sliced already", () => {
  beforeEach(() => vi.clearAllMocks());
  afterEach(() => vi.unstubAllGlobals());

  const add = () => screen.findByRole("button", { name: "Add to my files" });

  it("is put among the files, for the printer that is set", async () => {
    const get = vi.fn().mockResolvedValue(new Response("layers"));
    vi.stubGlobal("fetch", get);
    open("ELEGOO", "Saturn S");
    fireEvent.click(await add());
    await waitFor(() => expect(enqueue).toHaveBeenCalledOnce());
    const path = "/test-pieces/meepearl-rook-elegoo-saturn-s.ctb";
    expect(get).toHaveBeenCalledWith(path);
    const [[files, folder]] = enqueue.mock.calls;
    expect(folder).toBe(".");
    expect(files).toHaveLength(1);
    expect(files[0].name).toBe("meepearl-rook-elegoo-saturn-s.ctb");
    expect(files[0].size).toBe("layers".length);
    expect(
      screen.getByText(
        /for the ELEGOO Saturn S, for a standard resin: 2\.5 s a layer, 30 s for the first ones\. We have not printed it yet\./,
      ),
    ).toBeVisible();
  });

  it.each([
    ["an error", new Response("", { status: 502 })],
    [
      "the page in its place",
      new Response("<!doctype html>", {
        headers: { "Content-Type": "text/html; charset=utf-8" },
      }),
    ],
  ])("says so when it gets %s, and sends nothing", async (_, answer) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(answer));
    open("ELEGOO", "Mars");
    fireEvent.click(await add());
    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(
        "The file could not be fetched. Try again.",
      ),
    );
    expect(enqueue).not.toHaveBeenCalled();
    expect(await add()).toHaveAttribute("aria-disabled", "false");
  });

  it("waits for the file being sent", async () => {
    const get = vi.fn();
    vi.stubGlobal("fetch", get);
    open("ELEGOO", "Mars", true);
    fireEvent.click(await add());
    expect(get).not.toHaveBeenCalled();
  });

  it.each([
    ["Anycubic", "Photon"],
    [undefined, undefined],
  ])("is not offered without its times: %s %s", async (brand, model) => {
    open(brand, model);
    await waitFor(() => expect(api.settings).toHaveBeenCalled());
    await screen.findByRole("link", { name: "Download the 3D file" });
    expect(
      screen.queryByRole("button", { name: "Add to my files" }),
    ).toBeNull();
  });

  it("is not offered when the printer is only watched", async () => {
    status.only_watched = true;
    try {
      open("ELEGOO", "Saturn S");
      await waitFor(() => expect(api.settings).toHaveBeenCalled());
      await screen.findByRole("link", { name: "Download the 3D file" });
      expect(
        screen.queryByRole("button", { name: "Add to my files" }),
      ).toBeNull();
    } finally {
      status.only_watched = false;
    }
  });

  it("is not offered when the printer is reached in a way that takes other files", async () => {
    const told = document.createElement("meta");
    told.name = "supported-extensions";
    told.content = ".sl1";
    document.head.appendChild(told);
    try {
      open("ELEGOO", "Saturn S");
      await waitFor(() => expect(api.settings).toHaveBeenCalled());
      await screen.findByRole("link", { name: "Download the 3D file" });
      expect(
        screen.queryByRole("button", { name: "Add to my files" }),
      ).toBeNull();
      // It is good for the printer all the same, by another way.
      expect(screen.getByText("ELEGOO Saturn S").closest("a")).toHaveAttribute(
        "download",
      );
    } finally {
      told.remove();
    }
  });

  it("can be downloaded for each of the printers", () => {
    open();
    expect(slicedRooks).toHaveLength(9);
    for (const { printer, file } of slicedRooks) {
      const link = screen.getByText(printer).closest("a");
      expect(link).toHaveAttribute("href", file);
      expect(link).toHaveAttribute("download");
      expect(existsSync(`public${file}`)).toBe(true);
    }
  });
});

describe("the page of the test pieces", () => {
  beforeEach(() => open());

  it("gives the one that it holds, and says whose it is", () => {
    const rook = screen.getByRole("region", { name: "The Meepearl rook" });
    const get = within(rook).getByRole("link", {
      name: "Download the 3D file",
    });
    expect(get).toHaveAttribute("download");
    expect(get).toHaveAttribute("href", "/test-pieces/meepearl-rook.stl");
    // What its licence asks for: whose it was, and what was changed.
    expect(rook).toHaveTextContent(
      "Made from the rook of Brad Hill for his printer LittleRP (2014), then for Make: magazine (2015): our name in place of theirs, and a pearl on top.",
    );
    for (const [name, thing] of [
      ["The rook of LittleRP", "399545"],
      ["The one of Make:", "533652"],
    ]) {
      expect(within(rook).getByRole("link", { name })).toHaveAttribute(
        "href",
        `https://www.thingiverse.com/thing:${thing}`,
      );
    }
    expect(
      within(rook).getByRole("link", { name: "Licence CC BY-SA" }),
    ).toHaveAttribute(
      "href",
      expect.stringContaining("creativecommons.org/licenses/by-sa/"),
    );
    // Meepearl slices nothing.
    expect(rook).toHaveTextContent("Slice it with your slicer");
  });

  it("sends to the site of who makes each of the others", () => {
    const others = screen.getByRole("region", { name: "To set the exposure" });
    for (const { name, maker, site } of testPieces) {
      const link = within(others).getByRole("link", { name });
      expect(link).toHaveAttribute("href", site);
      expect(link).toHaveAttribute("rel", "noreferrer");
      expect(site).toMatch(/^https:/);
      expect(link.closest("li")).toHaveTextContent(maker);
    }
  });

  it("leads back to the files, and has its place in the guide", () => {
    expect(screen.getByRole("link", { name: "Files" })).toHaveAttribute(
      "href",
      "/files",
    );
    expect(helpHere("/files/test-pieces")).toEqual([
      "screens.help-test-pieces",
    ]);
  });
});
