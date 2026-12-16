import { describe, it, expect, vi, beforeEach } from "vitest";
import {
  api,
  ApiError,
  mapPrinterState,
  formatTime,
  formatFileSize,
} from "./api";

describe("mapPrinterState", () => {
  it("maps PRINTING to printing", () => {
    expect(mapPrinterState("PRINTING")).toBe("printing");
  });

  it("maps STARTING_PRINT to printing", () => {
    expect(mapPrinterState("STARTING_PRINT")).toBe("printing");
  });

  it("maps PAUSED to paused", () => {
    expect(mapPrinterState("PAUSED")).toBe("paused");
  });

  it("maps CLOSED to offline", () => {
    expect(mapPrinterState("CLOSED")).toBe("offline");
  });

  it("maps IDLE to idle", () => {
    expect(mapPrinterState("IDLE")).toBe("idle");
  });

  it("maps unknown states to idle", () => {
    expect(mapPrinterState("UNKNOWN")).toBe("idle");
  });
});

describe("formatTime", () => {
  it("formats seconds to minutes only", () => {
    expect(formatTime(300)).toBe("5m");
  });

  it("formats seconds to hours and minutes", () => {
    expect(formatTime(3720)).toBe("1h 2m");
  });

  it("formats zero seconds", () => {
    expect(formatTime(0)).toBe("0m");
  });

  it("formats large values", () => {
    expect(formatTime(16740)).toBe("4h 39m");
  });
});

describe("formatFileSize", () => {
  it("formats bytes", () => {
    expect(formatFileSize(512)).toBe("512 B");
  });

  it("formats kilobytes", () => {
    expect(formatFileSize(2048)).toBe("2.0 KB");
  });

  it("formats megabytes", () => {
    expect(formatFileSize(48_200_000)).toBe("46.0 MB");
  });
});

describe("api client", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("fetches print status", async () => {
    const mockResponse = {
      state: "IDLE",
      selected_file: "",
      progress: 0,
    };
    vi.spyOn(global, "fetch").mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockResponse),
    } as Response);

    const result = await api.printStatus();
    expect(result).toEqual(mockResponse);
    expect(fetch).toHaveBeenCalledWith("/api/print_status", expect.any(Object));
  });

  it("fetches file list with path", async () => {
    const mockResponse = { files: [], directories: [] };
    vi.spyOn(global, "fetch").mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockResponse),
    } as Response);

    await api.listFiles("subdir");
    expect(fetch).toHaveBeenCalledWith(
      "/api/list_files?path=subdir",
      expect.any(Object),
    );
  });

  it("throws on non-ok response", async () => {
    vi.spyOn(global, "fetch").mockResolvedValue({
      ok: false,
      status: 500,
      statusText: "Internal Server Error",
    } as Response);

    await expect(api.printStatus()).rejects.toThrow("API error: 500");
  });

  it("keeps the title and description the backend sends", async () => {
    vi.spyOn(global, "fetch").mockResolvedValue({
      ok: false,
      status: 409,
      statusText: "Conflict",
      json: () =>
        Promise.resolve({
          title: "Printer Busy",
          description: "The printer is still lifting; try again.",
          traceback: "...",
        }),
    } as Response);

    const error = await api.printerCommand("resume_print").catch((e) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error.message).toBe("API error: 409 Conflict");
    expect(error.status).toBe(409);
    expect(error.title).toBe("Printer Busy");
    expect(error.description).toBe("The printer is still lifting; try again.");
  });

  it("copes with an error body that is not JSON", async () => {
    vi.spyOn(global, "fetch").mockResolvedValue({
      ok: false,
      status: 502,
      statusText: "Bad Gateway",
      json: () => Promise.reject(new SyntaxError("Unexpected token <")),
    } as Response);

    const error = await api.printStatus().catch((e) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(502);
    expect(error.title).toBeUndefined();
    expect(error.description).toBeUndefined();
  });

  it("sends CSRF token from meta tag", async () => {
    const meta = document.createElement("meta");
    meta.name = "csrf-token";
    meta.content = "test-csrf-token";
    document.head.appendChild(meta);

    vi.spyOn(global, "fetch").mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({}),
    } as Response);

    await api.printStatus();
    expect(fetch).toHaveBeenCalledWith(
      "/api/print_status",
      expect.objectContaining({
        headers: expect.objectContaining({
          "X-CSRFToken": "test-csrf-token",
        }),
      }),
    );

    document.head.removeChild(meta);
  });

  it("sends printer commands with POST", async () => {
    vi.spyOn(global, "fetch").mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ success: true }),
    } as Response);

    await api.printerCommand("pause_print");
    expect(fetch).toHaveBeenCalledWith(
      "/api/printer/command/pause_print",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("sends filename with start_print command", async () => {
    vi.spyOn(global, "fetch").mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ success: true }),
    } as Response);

    await api.printerCommand("start_print", "test.ctb");
    expect(fetch).toHaveBeenCalledWith(
      "/api/printer/command/start_print?filename=test.ctb",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("generates correct file preview URL", () => {
    expect(api.filePreviewUrl("subdir/test.ctb", 7)).toBe(
      "/api/file_preview?filename=subdir%2Ftest.ctb&v=7",
    );
  });

  it("creates a directory with POST", async () => {
    vi.spyOn(global, "fetch").mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ success: true }),
    } as Response);

    await api.createDirectory("foo/bar", "new_dir");
    expect(fetch).toHaveBeenCalledWith(
      "/api/create_directory?path=foo%2Fbar&name=new_dir",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("uploads a file with path query", async () => {
    vi.spyOn(global, "fetch").mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ success: true }),
    } as Response);

    const file = new File(["x"], "test.ctb", {
      type: "application/octet-stream",
    });
    await api.uploadFile(file, "foo/bar");
    expect(fetch).toHaveBeenCalledWith(
      "/api/upload_file?path=foo%2Fbar",
      expect.objectContaining({ method: "POST", body: expect.any(FormData) }),
    );
  });
});

describe("CSRF token outside a page Flask rendered", () => {
  let meta: HTMLMetaElement;

  beforeEach(() => {
    vi.restoreAllMocks();
    // What the Vite dev server serves: the template, not rendered.
    meta = document.createElement("meta");
    meta.name = "csrf-token";
    meta.content = "{{ csrf_token() }}";
    document.head.appendChild(meta);
    return () => document.head.removeChild(meta);
  });

  function mockFetch(token: Response | Error) {
    return vi.spyOn(global, "fetch").mockImplementation(async (input) => {
      if (input === "/api/csrf_token") {
        if (token instanceof Error) throw token;
        return token;
      }
      return {
        ok: true,
        json: () => Promise.resolve({ success: true }),
      } as Response;
    });
  }

  function tokenResponse(csrf_token: string) {
    return {
      ok: true,
      json: () => Promise.resolve({ csrf_token }),
    } as Response;
  }

  it("asks the backend for a token before an upload", async () => {
    mockFetch(tokenResponse("from-the-backend"));

    await api.uploadFile(new File(["x"], "test.ctb"), ".");

    expect(fetch).toHaveBeenNthCalledWith(1, "/api/csrf_token");
    expect(fetch).toHaveBeenNthCalledWith(
      2,
      "/api/upload_file?path=.",
      expect.objectContaining({
        headers: { "X-CSRFToken": "from-the-backend" },
      }),
    );
  });

  it("asks for a fresh token for every change", async () => {
    const fetchMock = mockFetch(tokenResponse("token"));

    await api.printerCommand("pause_print");
    await api.deleteFile("a.ctb");

    const tokenRequests = fetchMock.mock.calls.filter(
      ([url]) => url === "/api/csrf_token",
    );
    expect(tokenRequests).toHaveLength(2);
    expect(fetch).toHaveBeenLastCalledWith(
      "/api/delete_file?filename=a.ctb",
      expect.objectContaining({
        headers: expect.objectContaining({ "X-CSRFToken": "token" }),
      }),
    );
  });

  it("does not ask for a token to read", async () => {
    mockFetch(tokenResponse("unused"));

    await api.printStatus();

    expect(fetch).toHaveBeenCalledTimes(1);
    expect(fetch).toHaveBeenCalledWith("/api/print_status", {
      headers: {},
    });
  });

  it.each([
    ["the backend refuses", { ok: false } as Response],
    ["the backend is unreachable", new Error("offline")],
  ])("still sends the request when %s", async (_case, token) => {
    mockFetch(token);

    await api.createDirectory(".", "new");

    expect(fetch).toHaveBeenLastCalledWith(
      "/api/create_directory?path=.&name=new",
      { method: "POST", headers: {} },
    );
  });
});
