import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import {
  api,
  ApiError,
  mapPrinterState,
  formatFileSize,
  shouldRetry,
  forgetPageKey,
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

  it("says for how long to stir, and that the film may be touched", async () => {
    const fetchMock = vi.fn().mockImplementation(() =>
      Promise.resolve({
        ok: true,
        json: () => Promise.resolve({}),
      } as Response),
    );
    vi.spyOn(globalThis, "fetch").mockImplementation(fetchMock);
    const none = undefined;
    await api.printerCommand("start_print", "a.ctb", none, none, none, 10);
    await api.printerCommand("start_print", "a.ctb");
    await api.movePlate("stir", 5, true, false, true);
    await api.movePlate("stir", 5, true, false);
    const start = "/api/printer/command/start_print?filename=a.ctb";
    const [stirred, not, ...moves] = fetchMock.mock.calls;
    expect([stirred[0], not[0]]).toEqual([`${start}&stir=10`, start]);
    const asked = { what: "stir", minutes: 5, plate_empty: true, heat: false };
    expect(moves.map((call) => JSON.parse(call[1].body))).toEqual([
      { ...asked, touch_film: true, vat_checked: true },
      asked,
    ]);
  });

  it("fetches print status", async () => {
    const mockResponse = {
      state: "IDLE",
      selected_file: "",
      progress: 0,
    };
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockResponse),
    } as Response);

    const result = await api.printStatus();
    expect(result).toEqual(mockResponse);
    expect(fetch).toHaveBeenCalledWith("/api/print_status", expect.any(Object));
  });

  it("fetches file list with path", async () => {
    const mockResponse = { files: [], directories: [] };
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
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
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: false,
      status: 500,
      statusText: "Internal Server Error",
    } as Response);

    await expect(api.printStatus()).rejects.toThrow("API error: 500");
  });

  it("throws the explanation the server gave", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: false,
      status: 409,
      statusText: "CONFLICT",
      json: () =>
        Promise.resolve({
          code: "file_in_use",
          title: "File In Use",
          description: "model.ctb is in use by the print in progress.",
        }),
    } as Response);

    const error = await api.deleteFile("model.ctb").catch((e) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error.message).toBe("model.ctb is in use by the print in progress.");
    expect(error.status).toBe(409);
    expect(error.code).toBe("file_in_use");
  });

  it("sends CSRF token from meta tag", async () => {
    const meta = document.createElement("meta");
    meta.name = "csrf-token";
    meta.content = "test-csrf-token";
    document.head.appendChild(meta);

    vi.spyOn(globalThis, "fetch").mockResolvedValue({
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

  it("sends what sets the one-time code up as JSON, which the server reads", async () => {
    const fetchMock = vi.fn().mockImplementation(() =>
      Promise.resolve(
        new Response("{}", {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    globalThis.fetch = fetchMock;
    await api.confirmCode("287082");
    await api.removeCode("correct horse battery");
    for (const [index, body] of [
      [0, { code: "287082" }],
      [1, { current: "correct horse battery" }],
    ] as const) {
      const sent = fetchMock.mock.calls[index][1];
      expect(sent.headers["Content-Type"]).toBe("application/json");
      expect(JSON.parse(sent.body)).toEqual(body);
    }
  });

  it.each([
    ["https://printer.example.org", "https://printer.example.org"],
    ["https://printer.example.org:8443", "https://printer.example.org:8443"],
    ["http://printer.example.org", null],
    ["HTTPS://printer.example.org", null],
    ["https://user:pw@printer.example.org", null],
    ["https://user@printer.example.org", null],
    ["https://printer.example.org/settings", null],
    ["https://printer.example.org/", null],
    ["https://printer.example.org?x=1", null],
    ["https://printer.example.org#x", null],
    // Only as a browser would write it itself.
    ["https://printer.example.org ", null],
    ["https://printer.example.org:", null],
    ["https://%70rinter.example.org", null],
    ["https://printer.example.org\\", null],
    ["https://Printer.example.org", null],
    ["https://", null],
    ["https:// bad", null],
    ["javascript:alert(1)", null],
    ["", null],
    [42, null],
    [null, null],
  ])(
    "keeps the address %j only if it is an https origin: %j",
    async (sent, kept) => {
      globalThis.fetch = vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            possible: true,
            usable_here: false,
            public_name: "printer.example.org",
            address: sent,
            keys: [],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      );
      expect((await api.passkeys()).address).toBe(kept);
    },
  );

  it("reads the access keys defensively, and sends what makes and removes them", async () => {
    const answers = [
      { possible: 1, usable_here: "yes", public_name: 3, keys: "nope" },
      {
        possible: true,
        usable_here: true,
        public_name: "meepearl.example",
        keys: [{ id: "a", name: "Phone", created: 5, last_used: null }],
      },
      { challenge: "AQID" },
      { success: true, keys: [] },
      { success: true, keys: "x" },
    ];
    const fetchMock = vi.fn().mockImplementation(() =>
      Promise.resolve(
        new Response(JSON.stringify(answers.shift()), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    globalThis.fetch = fetchMock;
    expect(await api.passkeys()).toEqual({
      possible: false,
      usable_here: false,
      public_name: null,
      address: null,
      keys: [],
      only_from_internet: false,
      most: 10,
      name_at_most: 40,
    });
    expect((await api.passkeys()).keys).toHaveLength(1);
    expect(await api.startPasskey("pw", "My phone")).toEqual({
      challenge: "AQID",
    });
    expect(await api.finishPasskey("c", "a")).toEqual([]);
    expect(await api.removePasskey("pw", "a")).toEqual([]);
    expect(fetchMock.mock.calls[0][0]).toBe("/api/auth/passkeys");
    const bodies = fetchMock.mock.calls
      .slice(2)
      .map(([url, sent]) => [url, JSON.parse(sent.body)]);
    expect(bodies).toEqual([
      ["/api/auth/passkeys/start", { current: "pw", name: "My phone" }],
      ["/api/auth/passkeys/finish", { client: "c", attestation: "a" }],
      ["/api/auth/passkeys/remove", { current: "pw", id: "a" }],
    ]);
  });

  it("reads the limits the server says, and falls back to 10 and 40 otherwise", async () => {
    const answers = [
      { possible: true, most: 3, name_at_most: 12 },
      { possible: true },
      { possible: true, most: 0, name_at_most: -5 },
      { possible: true, most: "3", name_at_most: 1.5 },
      { possible: true, most: null, name_at_most: Infinity },
    ];
    globalThis.fetch = vi.fn().mockImplementation(() =>
      Promise.resolve(
        new Response(JSON.stringify(answers.shift()), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    const first = await api.passkeys();
    expect([first.most, first.name_at_most]).toEqual([3, 12]);
    for (let i = 0; i < 4; i += 1) {
      const odd = await api.passkeys();
      expect([odd.most, odd.name_at_most]).toEqual([10, 40]);
    }
  });

  it("reads the setting for the Internet only as true, and only if it is true", async () => {
    const answers = [
      { possible: true, only_from_internet: true },
      { possible: true, only_from_internet: "true" },
      { possible: true, only_from_internet: 1 },
      { possible: true },
    ];
    globalThis.fetch = vi.fn().mockImplementation(() =>
      Promise.resolve(
        new Response(JSON.stringify(answers.shift()), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    expect((await api.passkeys()).only_from_internet).toBe(true);
    expect((await api.passkeys()).only_from_internet).toBe(false);
    expect((await api.passkeys()).only_from_internet).toBe(false);
    expect((await api.passkeys()).only_from_internet).toBe(false);
  });

  it("sends the setting with the password, and reads the answer as the list is", async () => {
    const fetchMock = vi.fn().mockImplementation(() =>
      Promise.resolve(
        new Response(
          JSON.stringify({
            possible: true,
            usable_here: true,
            public_name: "meepearl.example",
            keys: [{ id: "a", name: "Phone", created: 5, last_used: null }],
            only_from_internet: true,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );
    globalThis.fetch = fetchMock;
    const set = await api.setKeysOnly("pw", true);
    expect(set.only_from_internet).toBe(true);
    expect(set.keys.map((key) => key.id)).toEqual(["a"]);
    expect(set.address).toBeNull();
    expect(fetchMock.mock.calls[0][0]).toBe("/api/auth/passkeys/only");
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      current: "pw",
      on: true,
    });
  });

  it("starts a sign-in with a key with an empty body, and gives what it answers", async () => {
    const asked = {
      challenge: "AQID",
      rpId: "meepearl.example",
      timeout: 120000,
      userVerification: "required",
      allowCredentials: [],
    };
    const fetchMock = vi.fn().mockImplementation(() =>
      Promise.resolve(
        new Response(JSON.stringify(asked), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    globalThis.fetch = fetchMock;
    expect(await api.startKeySignIn()).toEqual(asked);
    expect(fetchMock.mock.calls[0][0]).toBe("/api/auth/passkeys/signin/start");
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({});
  });

  it("finishes a sign-in with a key as a sign-in is: what was tried, as it is told", async () => {
    const body = {
      challenge: "AQID",
      id: "a",
      client: "b",
      data: "c",
      signature: "d",
      userHandle: null,
    };
    const fetchMock = vi.fn().mockImplementation(() =>
      Promise.resolve(
        new Response(
          JSON.stringify({
            success: true,
            csrf_token: "t",
            wrong_since_last_visit: 3,
            wrong_codes_since_last_visit: 1,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );
    globalThis.fetch = fetchMock;
    expect(await api.finishKeySignIn(body)).toEqual({
      passwords: 3,
      codes: 1,
      orMore: false,
    });
    expect(fetchMock.mock.calls[0][0]).toBe("/api/auth/passkeys/signin/finish");
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual(body);
  });

  describe("what a sign-in is given to carry", () => {
    const answered = () =>
      vi
        .fn()
        .mockImplementation(() =>
          Promise.resolve(
            new Response(
              JSON.stringify({ success: true, page_key: "k", csrf_token: "t" }),
              { status: 200, headers: { "Content-Type": "application/json" } },
            ),
          ),
        );
    afterEach(() => forgetPageKey());

    it("sends the page key and the token a password sign-in was given with what follows", async () => {
      const fetchMock = answered();
      globalThis.fetch = fetchMock;
      await api.signIn("correct horse battery");
      await api.printStatus();
      const headers = fetchMock.mock.calls[1][1].headers;
      expect(headers["X-Meepearl-Key"]).toBe("k");
      expect(headers["X-CSRFToken"]).toBe("t");
    });

    it("sends the page key and the token a key sign-in was given with what follows", async () => {
      const fetchMock = answered();
      globalThis.fetch = fetchMock;
      await api.finishKeySignIn({
        challenge: "AQID",
        id: "a",
        client: "b",
        data: "c",
        signature: "d",
        userHandle: null,
      });
      await api.printStatus();
      expect(fetchMock.mock.calls[0][0]).toBe(
        "/api/auth/passkeys/signin/finish",
      );
      const headers = fetchMock.mock.calls[1][1].headers;
      expect(headers["X-Meepearl-Key"]).toBe("k");
      expect(headers["X-CSRFToken"]).toBe("t");
    });
  });

  it("keeps only the access keys that have an id and a name as text", async () => {
    globalThis.fetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          possible: true,
          usable_here: true,
          public_name: "meepearl.example",
          keys: [
            { id: "a", name: "Phone", created: 5, last_used: null },
            { id: 7, name: "Number id", created: 5, last_used: null },
            { id: "b", created: 5, last_used: null },
            { id: "c", name: null, created: 5, last_used: null },
            null,
            "text",
          ],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    expect((await api.passkeys()).keys.map((key) => key.id)).toEqual(["a"]);
  });

  it("leaves the name out when there is none", async () => {
    const fetchMock = vi
      .fn()
      .mockImplementation(() =>
        Promise.resolve(new Response("{}", { status: 200 })),
      );
    globalThis.fetch = fetchMock;
    await api.startPasskey("pw");
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      current: "pw",
    });
  });

  describe("when the page's token is out of date", () => {
    // Real answers: what is read of one cannot be read again.
    const json = (status: number, body: unknown) => () =>
      Promise.resolve(
        new Response(JSON.stringify(body), {
          status,
          headers: { "Content-Type": "application/json" },
        }),
      );
    const refused = json(400, {
      code: "token_refused",
      title: "Page Out Of Date",
      description: "Reload the page and try again.",
    });
    const newToken = json(200, { csrf_token: "fresh-token" });
    const served = json(200, {});

    it("asks for a new one and sends the request again", async () => {
      const fetchMock = vi
        .fn()
        .mockImplementationOnce(refused)
        .mockImplementationOnce(newToken)
        .mockImplementationOnce(served);
      globalThis.fetch = fetchMock;

      await api.printerCommand("pause_print");

      expect(fetchMock.mock.calls.map((call) => call[0])).toEqual([
        "/api/printer/command/pause_print",
        "/api/csrf_token",
        "/api/printer/command/pause_print",
      ]);
      expect(fetchMock.mock.calls[2][1].headers["X-CSRFToken"]).toBe(
        "fresh-token",
      );
      // And keeps it for what follows.
      fetchMock.mockImplementationOnce(served);
      await api.printerCommand("resume_print");
      expect(fetchMock.mock.calls[3][1].headers["X-CSRFToken"]).toBe(
        "fresh-token",
      );
    });

    it("shows what the server said of a refusal it read to tell which", async () => {
      const fetchMock = vi
        .fn()
        .mockImplementationOnce(
          json(400, { code: "folder_too_deep", description: "Too deep." }),
        );
      globalThis.fetch = fetchMock;

      await expect(api.createDirectory(".", "x")).rejects.toMatchObject({
        message: "Too deep.",
      });
    });

    it("tries once only, then says what the server said", async () => {
      const fetchMock = vi
        .fn()
        .mockImplementationOnce(refused)
        .mockImplementationOnce(newToken)
        .mockImplementationOnce(refused);
      globalThis.fetch = fetchMock;

      // The answer was read once already, to tell why it was refused.
      await expect(api.printerCommand("pause_print")).rejects.toMatchObject({
        code: "token_refused",
        message: "Reload the page and try again.",
      });
      expect(fetchMock).toHaveBeenCalledTimes(3);
    });

    it("says what the server said when no new token can be had", async () => {
      const fetchMock = vi
        .fn()
        .mockImplementationOnce(refused)
        .mockImplementationOnce(() => Promise.reject(new Error("offline")));
      globalThis.fetch = fetchMock;

      await expect(api.printerCommand("pause_print")).rejects.toMatchObject({
        code: "token_refused",
      });
      expect(fetchMock).toHaveBeenCalledTimes(2);
    });

    it("does not send again a request refused for another reason", async () => {
      const fetchMock = vi.fn().mockResolvedValue({
        ok: false,
        status: 400,
        statusText: "BAD REQUEST",
        json: () =>
          Promise.resolve({
            code: "folder_too_deep",
            description: "Too deep.",
          }),
      });
      globalThis.fetch = fetchMock;

      await expect(api.createDirectory(".", "x")).rejects.toMatchObject({
        code: "folder_too_deep",
      });
      expect(fetchMock).toHaveBeenCalledTimes(1);
    });
  });

  it("sends printer commands with POST", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ success: true }),
    } as Response);

    await api.printerCommand("pause_print");
    expect(fetch).toHaveBeenCalledWith(
      "/api/printer/command/pause_print",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("sends what it posts as JSON with POST", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({}),
    } as Response);

    await api.confirmCode("123456");
    expect(fetch).toHaveBeenCalledWith(
      "/api/auth/code/confirm",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ code: "123456" }),
      }),
    );
  });

  it("sends filename with start_print command", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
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
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ success: true }),
    } as Response);

    await api.createDirectory("foo/bar", "new_dir");
    expect(fetch).toHaveBeenCalledWith(
      "/api/create_directory?path=foo%2Fbar&name=new_dir",
      expect.objectContaining({ method: "POST" }),
    );
  });

  describe("Retry-After", () => {
    const refusedWith = async (header: string | null) => {
      vi.spyOn(globalThis, "fetch").mockResolvedValue({
        ok: false,
        status: 429,
        statusText: "TOO MANY REQUESTS",
        headers: new Headers(header === null ? {} : { "Retry-After": header }),
        json: () =>
          Promise.resolve({
            code: "too_many_attempts",
            description: "Too many failed attempts.",
          }),
      } as Response);
      return api.printStatus().then(
        () => {
          throw new Error("should have been refused");
        },
        (e: unknown) => e as ApiError,
      );
    };

    it("keeps the delay the server asked for", async () => {
      expect((await refusedWith("7")).retryAfter).toBe(7);
      expect((await refusedWith("86400")).retryAfter).toBe(86400);
    });

    it("has none when the header is absent", async () => {
      expect((await refusedWith(null)).retryAfter).toBeUndefined();
    });

    it.each([
      "abc",
      "0",
      "-5",
      "7.5",
      "1e3",
      " ",
      "86401",
      "Wed, 21 Oct 2026 07:28:00 GMT",
    ])("ignores %j", async (value) => {
      expect((await refusedWith(value)).retryAfter).toBeUndefined();
    });
  });

  it("says when a refusal can be overridden", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: false,
      status: 409,
      statusText: "CONFLICT",
      json: () =>
        Promise.resolve({
          code: "printer_not_answering",
          title: "Printer Not Answering",
          description: "The printer is not answering.",
          can_be_overridden: true,
        }),
    } as Response);

    const error = await api.deleteFile("model.ctb").catch((e) => e);
    expect(error.canBeOverridden).toBe(true);
  });

  it("takes a refusal as final unless the server says otherwise", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: false,
      status: 409,
      statusText: "CONFLICT",
      json: () =>
        Promise.resolve({
          code: "file_in_use",
          title: "File In Use",
          description: "model.ctb is in use by the print in progress.",
          can_be_overridden: "yes",
        }),
    } as Response);

    const error = await api.deleteFile("model.ctb").catch((e) => e);
    expect(error.canBeOverridden).toBe(false);
  });

  it("deletes without the override unless asked", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ success: true }),
    } as Response);

    await api.deleteFile("a b.ctb");
    expect(fetch).toHaveBeenCalledWith(
      "/api/delete_file?filename=a+b.ctb",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("deletes with the override when asked", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ success: true }),
    } as Response);

    await api.deleteFile("model.ctb", { ignoreUnreachablePrinter: true });
    expect(fetch).toHaveBeenCalledWith(
      "/api/delete_file?filename=model.ctb&ignore_unreachable_printer=1",
      expect.objectContaining({ method: "POST" }),
    );
  });
});

describe("asking again after a failure", () => {
  it("does when nothing answered, a few times", () => {
    const down = new ApiError(0, "Meepearl cannot be reached.", "network");
    expect(shouldRetry(0, down)).toBe(true);
    expect(shouldRetry(1, down)).toBe(true);
    expect(shouldRetry(3, down)).toBe(false);
    // And on an error of the server's own.
    expect(shouldRetry(0, new ApiError(500, "x"))).toBe(true);
  });

  it("does not when the server said no: it would say so again", () => {
    for (const status of [400, 403, 404, 409]) {
      expect(shouldRetry(0, new ApiError(status, "x"))).toBe(false);
    }
  });
});
