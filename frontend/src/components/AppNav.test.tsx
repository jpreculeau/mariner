import { describe, it, expect, beforeEach, vi } from "vitest";
import { act, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { AppNav } from "./AppNav";
import { api, type SettingsResponse } from "@/lib/api";

const settings = (more: Partial<SettingsResponse["settings"]> = {}) => ({
  settings: {
    printer_profile: null,
    printer_display_name: null,
    uvtools_enabled: true,
    sdcp_enabled: true,
    assume_printer_off: false,
    adhesion_check: false,
    ...more,
  },
  restart_needed: false,
  can_restart: true,
  ask_which_printer: false,
});
const status = { state: "PRINTING", selected_file: "a.ctb", progress: 5 };

function renderNav(at: string) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[at]}>
        <AppNav />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return client;
}

describe("AppNav", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
    vi.spyOn(api, "settings").mockResolvedValue(settings());
    vi.spyOn(api, "printStatus").mockResolvedValue(status);
  });

  it("says what the printer does, until Meepearl answers no more", async () => {
    const client = renderNav("/files");
    expect(
      await screen.findByRole("status", { name: "Printer: Printing" }),
    ).toBeInTheDocument();
    vi.mocked(api.printStatus).mockRejectedValue(new Error("away"));
    await act(() => client.invalidateQueries({ queryKey: ["printStatus"] }));
    await waitFor(() => expect(screen.queryByRole("status")).toBeNull());
  });

  it.each(["waiting", "sending"])(
    "is not ready for another print while one is %s",
    async (what) => {
      vi.mocked(api.printStatus).mockResolvedValue({
        ...status,
        state: "IDLE",
      });
      vi.spyOn(api, "lastPrint").mockResolvedValue(null);
      vi.spyOn(api, "waiting").mockResolvedValue({
        waiting: null,
        ended: null,
        [what]: { id: "a", file: "a.ctb" },
      } as unknown as Awaited<ReturnType<typeof api.waiting>>);
      renderNav("/files");
      expect(
        await screen.findByRole("status", { name: "Printer: Waiting" }),
      ).toBeInTheDocument();
    },
  );

  it.each(["IDLE", "CLOSED"])(
    "says that its plate moves: %s",
    async (state) => {
      vi.mocked(api.printStatus).mockResolvedValue({ ...status, state });
      vi.spyOn(api, "lastPrint").mockResolvedValue(null);
      vi.spyOn(api, "plate").mockResolvedValue({
        possible: true,
        can_heat: false,
        moving: {
          id: "a",
          what: "stir",
          ends_at: null,
          heated: null,
          per_second: null,
          stops: false,
        },
        ended: null,
      });
      renderNav("/files");
      expect(
        await screen.findByRole("status", { name: "Printer: Moving" }),
      ).toBeInTheDocument();
    },
  );

  it.each(["IDLE", "CLOSED"])(
    "says that a robot is at work: %s",
    async (state) => {
      vi.mocked(api.printStatus).mockResolvedValue({ ...status, state });
      vi.spyOn(api, "lastPrint").mockResolvedValue(null);
      vi.spyOn(api, "robots").mockResolvedValue({
        robots: [],
        working: { id: "a", name: "Open the lid", why: null },
        ended: null,
      });
      renderNav("/files");
      expect(
        await screen.findByRole("status", { name: "Printer: Robot at work" }),
      ).toBeInTheDocument();
    },
  );

  it("has the name of the printer, or else its model", async () => {
    const saturn = {
      brand: "ELEGOO",
      model: "Saturn S",
      resolution: "4098x2560",
      xyz_size: "196.704x122.88x210",
    };
    vi.mocked(api.settings).mockResolvedValue(
      settings({ printer_profile: saturn }),
    );
    const client = renderNav("/");
    expect(await screen.findByText("ELEGOO Saturn S")).toBeInTheDocument();
    // As it is given in the settings.
    act(() =>
      client.setQueryData(
        ["settings"],
        settings({ printer_profile: saturn, printer_display_name: "Garage" }),
      ),
    );
    const named = await screen.findByText("Garage");
    expect(named).toBeInTheDocument();
    // Two lines rather than cut.
    expect(named).toHaveClass("line-clamp-2");
    expect(named).not.toHaveClass("truncate");
  });

  it("names its links", () => {
    renderNav("/");
    expect(screen.getByRole("link", { name: "Home" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Files" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "History" })).toHaveAttribute(
      "href",
      "/history",
    );
  });

  it("says which page is the one shown, not by colour alone", () => {
    renderNav("/files");
    expect(screen.getByRole("link", { name: "Files" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getByRole("link", { name: "Home" })).not.toHaveAttribute(
      "aria-current",
    );
  });

  it("is a named place to go to", () => {
    renderNav("/");
    expect(
      screen.getByRole("navigation", { name: "Main navigation" }),
    ).toBeInTheDocument();
  });
});
