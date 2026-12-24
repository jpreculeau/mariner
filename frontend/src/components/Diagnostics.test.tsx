import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, within, fireEvent } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Diagnostics as Shown } from "./Diagnostics";
import { api, ApiError, type Diagnostics } from "@/lib/api";
import { LanguageProvider } from "@/lib/i18n";

const AT = Date.UTC(2026, 11, 24, 8, 4, 58) / 1000;

const found: Diagnostics = {
  mariner: { version: "0.3.1" },
  computer: {
    model: "Raspberry Pi 5 Model B Rev 1.0",
    system: "Debian GNU/Linux 13 (trixie)",
    kernel: "6.12.47",
    python: "3.13.5",
    under_voltage: true,
  },
  printer: {
    port: "/dev/serial0",
    baudrate: 115200,
    port_state: "open",
    port_error: null,
    state: "PRINTING",
    state_age_secs: 4,
    idle_confirmed: true,
    firmware: null,
  },
  room: {
    files: { free_bytes: 12 * 1024 ** 3, total_bytes: 58 * 1024 ** 3 },
    spool: null,
  },
  exchanges: [
    {
      at: AT,
      command: "M23 <file .ctb, 12 chars>",
      answer: "File opened ... (41 chars)",
      ms: 35,
      outcome: "answered",
    },
    { at: AT - 9, command: "M6040", answer: "", ms: 1, outcome: "sent" },
  ],
  problems: [
    {
      at: AT - 30,
      level: "WARNING",
      where: "mariner.printer",
      what: "Cannot open printer serial port %s",
      error: "OSError",
    },
  ],
  problems_since_start: 5,
};

const renderIt = () =>
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <LanguageProvider>
        <Shown />
      </LanguageProvider>
    </QueryClientProvider>,
  );

describe("Diagnostics", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
    vi.spyOn(navigator, "languages", "get").mockReturnValue(["en"]);
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("says what is known, under headings", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(found);
    renderIt();

    expect(
      await screen.findByRole("heading", { level: 3, name: "Computer" }),
    ).toBeInTheDocument();
    for (const name of [
      "Mariner",
      "Printer",
      "Free space",
      "Last exchanges with the printer",
      "Last problems Mariner noted",
    ]) {
      expect(
        screen.getByRole("heading", { level: 3, name }),
      ).toBeInTheDocument();
    }
    expect(screen.getByText("Raspberry Pi 5 Model B Rev 1.0")).toBeVisible();
    expect(screen.getByText("/dev/serial0 at 115200 baud, open")).toBeVisible();
    // In the words of the dashboard, not the printer's own.
    expect(screen.getByText("Printing, 4 s ago")).toBeVisible();
    expect(screen.getByText("12.0 GB free of 58.0 GB")).toBeVisible();
    // A part the server could not read, and a firmware a print keeps from
    // being asked: nothing to do for it, so not said to do anything.
    expect(screen.getAllByText("Not known")).toHaveLength(2);
    // In words, not by colour alone.
    expect(screen.getByText(/Under-voltage: use a power supply/)).toBeVisible();
  });

  it("says that the supply is fine for the moment only", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue({
      ...found,
      computer: { ...found.computer!, under_voltage: false },
    });
    renderIt();

    expect(await screen.findByText("No under-voltage right now")).toBeVisible();
  });

  it("gives the advice to open the dashboard only where it helps", async () => {
    const advice = /Open the dashboard, then come straight back/;
    const firmwareOf = async (
      printer: Partial<NonNullable<Diagnostics["printer"]>>,
    ) => {
      vi.spyOn(api, "diagnostics").mockResolvedValue({
        ...found,
        room: { files: found.room.files, spool: found.room.spool },
        printer: { ...found.printer!, firmware: null, ...printer },
      });
      const { unmount } = renderIt();
      await screen.findByRole("heading", { level: 3, name: "Computer" });
      const row = screen.getByText("Printer firmware").nextElementSibling;
      const text = row?.textContent;
      unmount();
      return text;
    };

    // Nothing seen yet, or seen too long ago to be asked on: it helps.
    expect(await firmwareOf({ state: null, state_age_secs: null })).toMatch(
      advice,
    );
    expect(
      await firmwareOf({
        state: "IDLE",
        state_age_secs: 10,
        idle_confirmed: true,
      }),
    ).toMatch(advice);
    // Seen ready a moment ago, yet not answered: opening it changes nothing.
    expect(
      await firmwareOf({
        state: "IDLE",
        state_age_secs: 9,
        idle_confirmed: true,
      }),
    ).toBe("Not known");
    // A bare "ok" does not say that nothing is printing: it is not asked.
    expect(
      await firmwareOf({
        state: "IDLE",
        state_age_secs: 40,
        idle_confirmed: false,
      }),
    ).toBe("Not known");
    // While a print is on, or with the printer off: nor does it.
    for (const state of ["PRINTING", "PAUSED", "STARTING_PRINT", "CLOSED"]) {
      expect(await firmwareOf({ state, state_age_secs: 40 })).toBe("Not known");
    }
    // Said, when it is known.
    expect(await firmwareOf({ firmware: "V4.5.0_1.0", state: null })).toBe(
      "V4.5.0_1.0",
    );
  });

  it("says why the diagnostics could not be read, when the server says", async () => {
    vi.spyOn(api, "diagnostics").mockRejectedValue(
      new ApiError(
        403,
        "This is done from the local network alone.",
        "local_network_only",
      ),
    );
    renderIt();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The diagnostics could not be read. This is done from the local network alone.",
    );
  });

  it("says it in French by the code the server gives", async () => {
    vi.spyOn(navigator, "languages", "get").mockReturnValue(["fr"]);
    vi.spyOn(api, "diagnostics").mockRejectedValue(
      new ApiError(403, "In English.", "local_network_only"),
    );
    renderIt();

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Le diagnostic n'a pas pu être lu.");
    expect(alert).toHaveTextContent("réseau local");
    expect(alert).not.toHaveTextContent("In English.");
  });

  it("lets a keyboard scroll a table that is wider than the screen", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(found);
    renderIt();

    for (const name of [
      "Last exchanges with the printer",
      "Last problems Mariner noted",
    ]) {
      const region = await screen.findByRole("region", { name });
      expect(region).toHaveAttribute("tabindex", "0");
      expect(within(region).getByRole("table")).toBeVisible();
    }
  });

  it("lists the exchanges and the problems in tables with headings", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(found);
    renderIt();

    const exchanges = await screen.findByRole("table", {
      name: "Last exchanges with the printer",
    });
    expect(
      within(exchanges)
        .getAllByRole("columnheader")
        .map((heading) => heading.textContent),
    ).toEqual(["When", "Command", "Answer", "Took"]);
    const rows = within(exchanges).getAllByRole("row");
    expect(rows[1]).toHaveTextContent("M23 <file .ctb, 12 chars>");
    expect(rows[1]).toHaveTextContent("File opened ... (41 chars)");
    expect(rows[1]).toHaveTextContent("35 ms");
    // A restart is not answered: not taken for silence.
    expect(rows[2]).toHaveTextContent("(sent; none expected)");
    const problems = screen.getByRole("table", {
      name: "Last problems Mariner noted",
    });
    expect(within(problems).getAllByRole("row")[1]).toHaveTextContent(
      "Cannot open printer serial port %sOSError",
    );
    expect(screen.getByText("5 in all since Mariner started.")).toBeVisible();
  });

  it("says when there is none of them", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue({
      ...found,
      exchanges: [],
      problems: [],
      problems_since_start: 0,
    });
    renderIt();

    await screen.findByRole("heading", { level: 3, name: "Computer" });
    expect(screen.getAllByText("None since Mariner started.")).toHaveLength(2);
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("is read again on request, and says so", async () => {
    const read = vi.spyOn(api, "diagnostics").mockResolvedValue(found);
    renderIt();
    await screen.findByRole("heading", { level: 3, name: "Computer" });
    expect(read).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("status")).toHaveTextContent(/^Read at /);

    read.mockReturnValue(new Promise(() => {}));
    fireEvent.click(screen.getByRole("button", { name: "Read again" }));

    expect(read).toHaveBeenCalledTimes(2);
    expect(await screen.findByText("Reading…")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Reading…");
  });

  it("says that it could not be read", async () => {
    vi.spyOn(api, "diagnostics").mockRejectedValue(new Error("down"));
    renderIt();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The diagnostics could not be read.",
    );
    expect(screen.getByRole("button", { name: "Read again" })).toBeVisible();
  });

  it("gives the report as a text file named for the day", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(found);
    let made: Blob | undefined;
    const create = vi.fn((blob: Blob) => {
      made = blob;
      return "blob:report";
    });
    vi.stubGlobal("URL", { createObjectURL: create, revokeObjectURL: vi.fn() });
    let named = "";
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      named = this.download;
    });
    renderIt();
    await screen.findByRole("heading", { level: 3, name: "Computer" });

    fireEvent.click(
      screen.getByRole("button", { name: "Download the report" }),
    );

    expect(named).toMatch(/^mariner-report-\d{8}-\d{4}\.txt$/);
    expect(made?.type).toBe("text/plain;charset=utf-8");
    const text = await new Promise<string>((resolve) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result));
      reader.readAsText(made as Blob);
    });
    expect(text).toContain("Mariner diagnostic report");
    expect(text).toContain("Model: Raspberry Pi 5 Model B Rev 1.0");
  });

  it("puts the state and the port of the printer in the words of the page", async () => {
    vi.spyOn(navigator, "languages", "get").mockReturnValue(["fr"]);
    vi.spyOn(api, "diagnostics").mockResolvedValue({
      ...found,
      printer: { ...found.printer!, port: "(other)", state: "CLOSED" },
    });
    renderIt();

    expect(await screen.findByText("Hors ligne, il y a 4 s")).toBeVisible();
    expect(screen.getByText("(autre) à 115200 bauds, ouvert")).toBeVisible();
  });

  it("leaves a state the dashboard has no word for as the printer wrote it", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue({
      ...found,
      printer: { ...found.printer!, state: "SOMETHING_NEW" },
    });
    renderIt();

    expect(await screen.findByText("SOMETHING_NEW, 4 s ago")).toBeVisible();
  });

  it("is in French, with the report still in English", async () => {
    vi.spyOn(navigator, "languages", "get").mockReturnValue(["fr"]);
    vi.spyOn(api, "diagnostics").mockResolvedValue(found);
    renderIt();

    expect(
      await screen.findByRole("heading", { level: 3, name: "Ordinateur" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/Sous-tension\s: utilisez/)).toBeVisible();
    expect(screen.getByText("Impression en cours, il y a 4 s")).toBeVisible();
    expect(
      screen.getByRole("button", { name: "Télécharger le rapport" }),
    ).toBeVisible();
    expect(
      screen.getByRole("table", {
        name: "Derniers échanges avec l'imprimante",
      }),
    ).toBeVisible();
  });
});
