import { describe, it, expect } from "vitest";
import type { Diagnostics } from "./api";
import { reportFileName, reportText } from "./diagnostics";

const AT = Date.UTC(2026, 11, 24, 8, 4, 58) / 1000;
const NOW = new Date(Date.UTC(2026, 11, 24, 8, 5, 0));

const found: Diagnostics = {
  meepearl: { version: "0.3.1" },
  computer: {
    model: "Raspberry Pi 5 Model B Rev 1.0",
    system: "Debian GNU/Linux 13 (trixie)",
    kernel: "6.12.47",
    python: "3.13.5",
    under_voltage: false,
  },
  printer: {
    port: "/dev/serial0",
    baudrate: 115200,
    port_state: "open",
    port_error: null,
    state: "IDLE",
    state_age_secs: 4,
    idle_confirmed: true,
    firmware: "V4.5.0_1.0",
  },
  room: {
    files: { free_bytes: 12 * 1024 ** 3, total_bytes: 58 * 1024 ** 3 },
    spool: { free_bytes: 900 * 1024 ** 2, total_bytes: 2 * 1024 ** 3 },
  },
  exchanges: [
    {
      at: AT,
      command: "M23 <file .ctb, 12 chars>",
      answer: "File opened ... (41 chars)",
      ms: 35,
      outcome: "answered",
    },
    { at: AT - 5, command: "M4000", answer: "", ms: 2000, outcome: "silent" },
    { at: AT - 9, command: "M6040", answer: "", ms: 1, outcome: "sent" },
    {
      at: AT - 12,
      command: "M4000",
      answer: "",
      ms: 3,
      outcome: "port_error:SerialException",
    },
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
  problems_since_start: 3,
};

describe("reportText", () => {
  it("says what is known, in English whatever the page is read in", () => {
    localStorage.setItem("meepearl-language", "fr");
    const text = reportText(found, NOW);

    expect(text.split("\n")[0]).toBe("Meepearl diagnostic report");
    expect(text).toContain("Made on: 2026-12-24T08:05:00.000Z");
    expect(text).toContain("Meepearl version: 0.3.1");
    expect(text).toContain("Model: Raspberry Pi 5 Model B Rev 1.0");
    expect(text).toContain("Power supply: No under-voltage right now");
    expect(text).toContain("Serial port: /dev/serial0 at 115200 baud, open");
    expect(text).toContain("Last seen: IDLE, 4 s ago");
    expect(text).toContain("Printer firmware: V4.5.0_1.0");
    expect(text).toContain(
      "Drive of the files: 12.0\u00a0GB free of 58.0\u00a0GB",
    );
    expect(text).toContain(
      "2026-12-24T08:04:58.000Z  M23 <file .ctb, 12 chars>  File opened ... (41 chars)  35 ms",
    );
    expect(text).toContain("(nothing)");
    expect(text).toContain("(sent; none expected)");
    expect(text).toContain("Port error: SerialException");
    expect(text).toContain("3 in all since Meepearl started");
    expect(text).toContain(
      "2026-12-24T08:04:28.000Z  WARNING  mariner.printer  Cannot open printer serial port %s  OSError",
    );
  });

  it("keeps the printer's own names, as the server wrote them", () => {
    const text = reportText(
      {
        ...found,
        printer: {
          ...found.printer!,
          port: "(other)",
          state: "STARTING_PRINT",
        },
      },
      NOW,
    );

    expect(text).toContain("Serial port: (other) at 115200 baud, open");
    expect(text).toContain("Last seen: STARTING_PRINT, 4 s ago");
  });

  it("says that a part is not known where the server could not read it", () => {
    const text = reportText(
      {
        ...found,
        meepearl: null,
        computer: null,
        printer: null,
        room: { files: null, spool: null },
        exchanges: [],
        problems: [],
        problems_since_start: 0,
      },
      NOW,
    );

    expect(text).toContain("Meepearl version: Not known");
    expect(text).toContain("Model: Not known");
    expect(text).toContain("Serial port: Not known");
    expect(text).toContain("Drive of the files: Not known");
    expect(text).toContain("None since Meepearl started.");
  });

  it("writes nothing that is not on its list", () => {
    // What a server, a proxy or a later version might add.
    const more = {
      ...found,
      hostname: "SENTINEL-host",
      meepearl: { ...found.meepearl, address: "SENTINEL-198.51.100.7" },
      computer: { ...found.computer, hostname: "SENTINEL-host" },
      printer: { ...found.printer, display_name: "SENTINEL-name" },
      room: {
        ...found.room,
        files: { ...found.room.files, path: "/SENTINEL/files" },
        extra: { path: "/SENTINEL/other" },
      },
      exchanges: found.exchanges.map((entry) => ({
        ...entry,
        file: "SENTINEL.ctb",
      })),
      problems: found.problems.map((entry) => ({
        ...entry,
        address: "SENTINEL-203.0.113.5",
      })),
    } as unknown as Diagnostics;

    expect(reportText(more, NOW)).not.toContain("SENTINEL");
  });
});

describe("reportFileName", () => {
  it("has the day and the minute, and no name of a computer", () => {
    expect(reportFileName(new Date(2026, 11, 24, 9, 5))).toBe(
      "meepearl-report-20261224-0905.txt",
    );
  });
});
