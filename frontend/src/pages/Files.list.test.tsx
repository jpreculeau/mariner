import { describe, it, expect, vi, beforeEach } from "vitest";
import {
  render,
  screen,
  fireEvent,
  waitFor,
  within,
  createEvent,
} from "@testing-library/react";
import { fromMore } from "@/test/more";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import Files from "./Files";
import { UploadProvider } from "@/components/UploadProvider";
import { UploadStatus } from "@/components/UploadStatus";
import { api, ApiError, type FileListResponse } from "@/lib/api";
import { toast } from "@/components/ui/sonner";
import { LanguageProvider } from "@/lib/i18n";

vi.mock("@/components/ui/sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));

// Midday UTC: the same calendar day in every time zone worth testing.
const DAY = Date.UTC(2026, 2, 14, 12, 0, 0) / 1000;

const listing: FileListResponse = {
  directories: [
    { dirname: "dir-old", last_modified: DAY - 5000 },
    { dirname: "dir-new", last_modified: DAY },
    { dirname: ".dir-hidden", last_modified: DAY - 9000 },
  ],
  files: [
    {
      filename: "bravo.ctb",
      path: "bravo.ctb",
      can_be_printed: true,
      size_bytes: 2048,
      last_modified: DAY - 100,
    },
    {
      filename: "alpha.ctb",
      path: "alpha.ctb",
      can_be_printed: true,
      size_bytes: 48_200_000,
      last_modified: DAY - 300,
    },
    {
      filename: ".secret.ctb",
      path: ".secret.ctb",
      can_be_printed: false,
      size_bytes: 10,
      last_modified: DAY - 50,
    },
    {
      filename: "charlie.ctb",
      path: "charlie.ctb",
      can_be_printed: true,
      size_bytes: 500,
      last_modified: DAY - 200,
    },
  ],
};

function renderFilesAnd() {
  return render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter>
        <LanguageProvider>
          <UploadProvider>
            <UploadStatus />
            <Files />
          </UploadProvider>
        </LanguageProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function renderFiles() {
  const { container } = renderFilesAnd();
  return container.querySelector('input[type="file"]') as HTMLInputElement;
}

/** The names asked for, in the order the list shows them. */
function order(names: string[]): string[] {
  const text = screen.getByRole("region", { name: /Folder|Dossier/ })
    .textContent as string;
  return names
    .filter((name) => text.includes(name))
    .sort((a, b) => text.indexOf(a) - text.indexOf(b));
}

const everyName = [
  "dir-old",
  "dir-new",
  ".dir-hidden",
  "bravo.ctb",
  "alpha.ctb",
  ".secret.ctb",
  "charlie.ctb",
];

function sortBy(label: string) {
  fireEvent.change(
    screen.getByRole("combobox", { name: /Sort by|Trier par/ }),
    {
      target: { value: label },
    },
  );
}

function pickMany(input: HTMLInputElement, files: File[]) {
  fireEvent.change(input, { target: { files } });
}

function dragged(files: File[], types: string[] = ["Files"]) {
  return { dataTransfer: { types, files } };
}

beforeEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
  vi.mocked(toast.error).mockClear();
  vi.mocked(toast.success).mockClear();
  vi.spyOn(api, "listFiles").mockResolvedValue(structuredClone(listing));
});

describe("sorting the list", () => {
  it("shows the newest first, everything, by default", async () => {
    renderFiles();
    await screen.findByText("bravo.ctb");
    expect(order(everyName)).toEqual([
      "dir-new",
      "dir-old",
      ".dir-hidden",
      ".secret.ctb",
      "bravo.ctb",
      "charlie.ctb",
      "alpha.ctb",
    ]);
    expect(screen.getByRole("combobox", { name: "Sort by" })).toHaveValue(
      "modified-desc",
    );
  });

  it.each([
    [
      "modified-asc",
      ["dir-old", "dir-new"],
      ["alpha.ctb", "charlie.ctb", "bravo.ctb"],
    ],
    [
      "name-asc",
      ["dir-new", "dir-old"],
      ["alpha.ctb", "bravo.ctb", "charlie.ctb"],
    ],
    [
      "name-desc",
      ["dir-old", "dir-new"],
      ["charlie.ctb", "bravo.ctb", "alpha.ctb"],
    ],
    [
      "size-desc",
      ["dir-new", "dir-old"],
      ["alpha.ctb", "bravo.ctb", "charlie.ctb"],
    ],
    [
      "size-asc",
      ["dir-new", "dir-old"],
      ["charlie.ctb", "bravo.ctb", "alpha.ctb"],
    ],
  ])("sorts by %s, folders above the files", async (value, dirs, files) => {
    renderFiles();
    await screen.findByText("bravo.ctb");

    sortBy(value);

    expect(order([...dirs, ...files])).toEqual([...dirs, ...files]);
  });

  it("keeps the folders above the files whatever the order", async () => {
    renderFiles();
    await screen.findByText("bravo.ctb");
    for (const [value] of [["name-desc"], ["size-asc"], ["modified-asc"]]) {
      sortBy(value);
      const names = order(["dir-old", "dir-new", "alpha.ctb", "charlie.ctb"]);
      expect(names.slice(0, 2).sort()).toEqual(["dir-new", "dir-old"]);
    }
  });

  it("names the orders in English", async () => {
    renderFiles();
    await screen.findByText("bravo.ctb");
    const select = screen.getByRole("combobox", { name: "Sort by" });
    expect(
      within(select)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual([
      "Newest first",
      "Oldest first",
      "Name, A to Z",
      "Name, Z to A",
      "Largest first",
      "Smallest first",
    ]);
  });

  it("restores the choice kept from the last visit", async () => {
    localStorage.setItem(
      "meepearl-file-list",
      JSON.stringify({ key: "name", direction: "desc", hideHidden: true }),
    );
    renderFiles();
    await screen.findByText("bravo.ctb");

    expect(screen.getByRole("combobox", { name: "Sort by" })).toHaveValue(
      "name-desc",
    );
    expect(order(["alpha.ctb", "charlie.ctb"])).toEqual([
      "charlie.ctb",
      "alpha.ctb",
    ]);
    expect(screen.queryByText(".secret.ctb")).toBeNull();
  });

  it("keeps what the reader chooses for the next visit", async () => {
    renderFiles();
    await screen.findByText("bravo.ctb");

    sortBy("size-asc");
    fireEvent.click(fromMore("Show hidden files", "More actions", "checkbox"));

    expect(
      JSON.parse(localStorage.getItem("meepearl-file-list") ?? ""),
    ).toEqual({ key: "size", direction: "asc", hideHidden: true });
  });

  it("falls back to the default when the kept value is broken", async () => {
    localStorage.setItem("meepearl-file-list", "{not json");
    renderFiles();
    await screen.findByText("bravo.ctb");
    expect(screen.getByRole("combobox", { name: "Sort by" })).toHaveValue(
      "modified-desc",
    );
    expect(screen.getByText(".secret.ctb")).toBeInTheDocument();
  });
});

describe("hidden files", () => {
  it("are shown or not by a box behind More", async () => {
    renderFiles();
    await screen.findByText("bravo.ctb");
    const button = fromMore("Show hidden files", "More actions", "checkbox");
    expect(button).toBeChecked();

    fireEvent.click(button);

    expect(button).not.toBeChecked();
    expect(screen.queryByText(".secret.ctb")).toBeNull();
    expect(screen.queryByText(".dir-hidden")).toBeNull();
    expect(screen.getByText("bravo.ctb")).toBeInTheDocument();

    fireEvent.click(button);

    expect(screen.getByText(".secret.ctb")).toBeInTheDocument();
  });

  it("says when a folder holds nothing but hidden files", async () => {
    vi.mocked(api.listFiles).mockResolvedValue({
      directories: [],
      files: [listing.files[2]],
    });
    renderFiles();
    await screen.findByText(".secret.ctb");

    fireEvent.click(fromMore("Show hidden files", "More actions", "checkbox"));

    expect(screen.queryByText("This folder is empty.")).toBeNull();
    expect(
      screen.getByText("Only hidden files are here. Show them to see them."),
    ).toBeInTheDocument();
  });
});

describe("what each row says", () => {
  it("gives the size and the date of a file, and the date of a folder", async () => {
    renderFiles();
    await screen.findByText("bravo.ctb");
    const date = new Intl.DateTimeFormat("en", { dateStyle: "medium" }).format(
      new Date(DAY * 1000),
    );

    const alpha = screen.getByText("alpha.ctb").closest("li") as HTMLElement;
    expect(alpha.textContent).toContain("46.0\u00a0MB");
    expect(alpha.textContent).toContain(date);
    const bravo = screen.getByText("bravo.ctb").closest("li") as HTMLElement;
    expect(bravo.textContent).toContain("2.0\u00a0KB");
    const dir = screen.getByText("dir-new").closest("li") as HTMLElement;
    expect(dir.textContent).toContain(date);
  });

  it("shows nothing for a size or a date that is missing", async () => {
    vi.mocked(api.listFiles).mockResolvedValue({
      directories: [{ dirname: "bare" }],
      files: [
        { filename: "bare.ctb", path: "bare.ctb", can_be_printed: false },
        {
          // A dangling link: stat fails and the server says 0.
          filename: "link.ctb",
          path: "link.ctb",
          can_be_printed: false,
          size_bytes: 0,
          last_modified: 0,
        },
      ],
    });
    renderFiles();
    await screen.findByText("bare.ctb");
    const region = screen.getByRole("region", { name: "Folder: /" });
    expect(region.textContent).not.toMatch(/1970|1 Jan|\bB\b/);
  });

  it("writes them in the language of the page", async () => {
    localStorage.setItem("meepearl-language", "fr");
    renderFiles();
    await screen.findByText("alpha.ctb");
    const alpha = screen.getByText("alpha.ctb").closest("li") as HTMLElement;
    expect(alpha.textContent).toContain("46,0\u00a0Mo");
    const date = new Intl.DateTimeFormat("fr", { dateStyle: "medium" }).format(
      new Date(DAY * 1000),
    );
    expect(alpha.textContent).toContain(date);
  });
});

describe("French", () => {
  it("names the new controls", async () => {
    localStorage.setItem("meepearl-language", "fr");
    renderFiles();
    await screen.findByText("alpha.ctb");
    const select = screen.getByRole("combobox", { name: "Trier par" });
    expect(
      within(select)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual([
      "Plus récents d'abord",
      "Plus anciens d'abord",
      "Nom, de A à Z",
      "Nom, de Z à A",
      "Plus gros d'abord",
      "Plus petits d'abord",
    ]);
    expect(
      fromMore("Afficher les fichiers cachés", "Autres actions", "checkbox"),
    ).toBeChecked();
    fireEvent.dragEnter(
      screen.getByRole("region", { name: /Dossier/ }),
      dragged([]),
    );
    expect(
      screen.getByText("Déposez des fichiers ici pour les envoyer"),
    ).toBeInTheDocument();
  });
});

describe("several files", () => {
  const file = (name: string) => new File(["x"], name);

  it("lets several be picked", () => {
    const input = renderFiles();
    expect(input).toHaveAttribute("multiple");
  });

  it("sends the picked files one after another, in order", async () => {
    const releases: (() => void)[] = [];
    const sent: string[] = [];
    vi.spyOn(api, "uploadFile").mockImplementation((f: File) => {
      sent.push(f.name);
      return new Promise<void>((resolve) => releases.push(resolve));
    });
    const input = renderFiles();
    await screen.findByText("bravo.ctb");

    pickMany(input, [file("one.ctb"), file("two.ctb"), file("three.ctb")]);

    await waitFor(() => expect(sent).toEqual(["one.ctb"]));
    releases[0]();
    await waitFor(() => expect(sent).toEqual(["one.ctb", "two.ctb"]));
    releases[1]();
    await waitFor(() =>
      expect(sent).toEqual(["one.ctb", "two.ctb", "three.ctb"]),
    );
    releases[2]();
    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith("three.ctb uploaded"),
    );
  });

  it("goes on with the next file when one is refused", async () => {
    vi.spyOn(api, "uploadFile")
      .mockRejectedValueOnce(new ApiError(409, "one.ctb is printing.", "x"))
      .mockResolvedValue();
    const input = renderFiles();
    await screen.findByText("bravo.ctb");

    pickMany(input, [file("one.ctb"), file("two.ctb")]);

    await waitFor(() => expect(api.uploadFile).toHaveBeenCalledTimes(2));
    expect(toast.error).toHaveBeenCalledWith(
      "one.ctb is printing.",
      expect.stringMatching(/^errors\.error-/),
    );
    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith("two.ctb uploaded"),
    );
  });

  it("goes on with the next file when one has a name the server would refuse", async () => {
    vi.spyOn(api, "uploadFile").mockResolvedValue();
    const input = renderFiles();
    await screen.findByText("bravo.ctb");

    pickMany(input, [file("bad:name.ctb"), file("two.ctb")]);

    await waitFor(() => expect(api.uploadFile).toHaveBeenCalledTimes(1));
    expect(vi.mocked(api.uploadFile).mock.calls[0][0].name).toBe("two.ctb");
    expect(toast.error).toHaveBeenCalledTimes(1);
  });

  it("waits for the answer to the question before going on", async () => {
    const unanswered = new ApiError(
      409,
      "The printer is not answering.",
      "printer_not_answering",
      "Printer Not Answering",
      true,
    );
    const upload = vi
      .spyOn(api, "uploadFile")
      .mockRejectedValueOnce(unanswered)
      .mockResolvedValue();
    const input = renderFiles();
    await screen.findByText("bravo.ctb");

    pickMany(input, [file("one.ctb"), file("two.ctb")]);

    fireEvent.click(await screen.findByText("Replace anyway"));
    await waitFor(() => expect(upload).toHaveBeenCalledTimes(3));
    expect(upload.mock.calls.map(([f]) => f.name)).toEqual([
      "one.ctb",
      "one.ctb",
      "two.ctb",
    ]);
  });

  it("names the file the question is about, and says that others wait", async () => {
    const unanswered = new ApiError(
      409,
      "The printer is not answering.",
      "printer_not_answering",
      "Printer Not Answering",
      true,
    );
    vi.spyOn(api, "uploadFile")
      .mockRejectedValueOnce(unanswered)
      .mockResolvedValue();
    const input = renderFiles();
    await screen.findByText("bravo.ctb");

    pickMany(input, [file("one.ctb"), file("two.ctb"), file("three.ctb")]);

    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveTextContent("File: one.ctb");
    expect(dialog).toHaveTextContent(
      "2 more files waiting. They are sent next, whatever you answer.",
    );
  });

  it("speaks of one file that waits as of one", async () => {
    const unanswered = new ApiError(
      409,
      "The printer is not answering.",
      "printer_not_answering",
      "Printer Not Answering",
      true,
    );
    vi.spyOn(api, "uploadFile")
      .mockRejectedValueOnce(unanswered)
      .mockResolvedValue();
    const input = renderFiles();
    await screen.findByText("bravo.ctb");

    pickMany(input, [file("one.ctb"), file("two.ctb")]);

    expect(await screen.findByRole("dialog")).toHaveTextContent(
      "1 more file waiting. It is sent next, whatever you answer.",
    );
  });

  it("leaves dropped files to the browser again once the page is left", async () => {
    const { unmount } = renderFilesAnd();
    await screen.findByText("bravo.ctb");
    unmount();

    const over = createEvent.dragOver(document.body, dragged([file("a.ctb")]));
    fireEvent(document.body, over);
    expect(over.defaultPrevented).toBe(false);
  });

  it("says nothing of others when the question is about the only file", async () => {
    const unanswered = new ApiError(
      409,
      "The printer is not answering.",
      "printer_not_answering",
      "Printer Not Answering",
      true,
    );
    vi.spyOn(api, "uploadFile").mockRejectedValueOnce(unanswered);
    const input = renderFiles();
    await screen.findByText("bravo.ctb");

    pickMany(input, [file("one.ctb")]);

    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveTextContent("File: one.ctb");
    expect(dialog).not.toHaveTextContent("waiting");
  });

  it("holds the queue while the question is open, and goes on when it is backed out of", async () => {
    const unanswered = new ApiError(
      409,
      "The printer is not answering.",
      "printer_not_answering",
      "Printer Not Answering",
      true,
    );
    const upload = vi
      .spyOn(api, "uploadFile")
      .mockRejectedValueOnce(unanswered)
      .mockResolvedValue();
    const input = renderFiles();
    await screen.findByText("bravo.ctb");

    pickMany(input, [file("one.ctb"), file("two.ctb")]);

    await screen.findByText("Replace anyway");
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(upload).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByText("Cancel"));

    await waitFor(() => expect(upload).toHaveBeenCalledTimes(2));
    expect(upload.mock.calls[1][0].name).toBe("two.ctb");
  });

  it("goes on with the next file when the upload under way is given up", async () => {
    const upload = vi
      .spyOn(api, "uploadFile")
      .mockImplementationOnce(
        (_f, _p, _o, _progress, signal?: AbortSignal) =>
          new Promise<void>((_resolve, reject) =>
            signal?.addEventListener("abort", () =>
              reject(new ApiError(0, "Cancelled.", "cancelled")),
            ),
          ),
      )
      .mockResolvedValue();
    const input = renderFiles();
    await screen.findByText("bravo.ctb");

    pickMany(input, [file("one.ctb"), file("two.ctb")]);
    fireEvent.click(
      await screen.findByRole("button", { name: "Cancel the upload" }),
    );

    await waitFor(() => expect(upload).toHaveBeenCalledTimes(2));
    expect(upload.mock.calls[1][0].name).toBe("two.ctb");
  });

  it("says how many files are waiting, in the live area", async () => {
    const releases: (() => void)[] = [];
    vi.spyOn(api, "uploadFile").mockImplementation(
      () => new Promise<void>((resolve) => releases.push(resolve)),
    );
    const input = renderFiles();
    await screen.findByText("bravo.ctb");

    pickMany(input, [file("one.ctb"), file("two.ctb"), file("three.ctb")]);

    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent(
        "2 more files waiting",
      ),
    );
    releases[0]();
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent(
        "1 more file waiting",
      ),
    );
    releases[1]();
    await waitFor(() =>
      expect(screen.getByRole("status")).not.toHaveTextContent("waiting"),
    );
    releases[2]();
  });

  it("says it in French", async () => {
    localStorage.setItem("meepearl-language", "fr");
    vi.spyOn(api, "uploadFile").mockReturnValue(new Promise<void>(() => {}));
    const input = renderFiles();
    await screen.findByText("alpha.ctb");

    pickMany(input, [file("one.ctb"), file("two.ctb"), file("three.ctb")]);

    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent(
        "2 autres fichiers en attente",
      ),
    );
  });
});

describe("dropping files on the list", () => {
  const file = (name: string) => new File(["x"], name);
  const zone = () => screen.getByRole("region", { name: /^Folder: / });
  const hint = "Drop files here to upload them";

  it("shows a drop zone while files are dragged over, and not otherwise", async () => {
    renderFiles();
    await screen.findByText("bravo.ctb");
    expect(screen.queryByText(hint)).toBeNull();

    fireEvent.dragEnter(zone(), dragged([]));
    expect(screen.getByText(hint)).toBeInTheDocument();

    fireEvent.dragLeave(zone(), dragged([]));
    expect(screen.queryByText(hint)).toBeNull();
  });

  it("ignores what is not a file: text, links", async () => {
    renderFiles();
    await screen.findByText("bravo.ctb");

    fireEvent.dragEnter(zone(), dragged([], ["text/plain", "text/uri-list"]));

    expect(screen.queryByText(hint)).toBeNull();
  });

  it("does not flicker when the drag crosses what is inside the list", async () => {
    renderFiles();
    await screen.findByText("bravo.ctb");
    const row = screen.getByText("bravo.ctb");

    fireEvent.dragEnter(zone(), dragged([]));
    fireEvent.dragEnter(row, dragged([]));
    // The browser says it has left the list for the row, then...
    fireEvent.dragLeave(zone(), dragged([]));
    expect(screen.getByText(hint)).toBeInTheDocument();
    // ... that it has left the row, for good.
    fireEvent.dragLeave(row, dragged([]));
    expect(screen.queryByText(hint)).toBeNull();
  });

  it("uploads what is dropped to the folder shown, and stops the browser from opening it", async () => {
    vi.mocked(api.listFiles).mockResolvedValue({
      directories: [{ dirname: "batch" }],
      files: [],
    });
    vi.spyOn(api, "uploadFile").mockResolvedValue();
    renderFiles();
    fireEvent.click(await screen.findByText("batch"));
    await waitFor(() =>
      expect(api.listFiles).toHaveBeenLastCalledWith("batch"),
    );
    const dropped = file("dropped.ctb");

    fireEvent.dragEnter(zone(), dragged([dropped]));
    const notOpened = fireEvent.drop(zone(), dragged([dropped]));

    expect(notOpened).toBe(false);
    expect(screen.queryByText(hint)).toBeNull();
    await waitFor(() => expect(api.uploadFile).toHaveBeenCalledTimes(1));
    expect(api.uploadFile).toHaveBeenCalledWith(
      dropped,
      "batch",
      { ignoreUnreachablePrinter: false },
      expect.any(Function),
      expect.any(AbortSignal),
    );
  });

  it("leaves a dropped piece of text to the browser", async () => {
    vi.spyOn(api, "uploadFile").mockResolvedValue();
    renderFiles();
    await screen.findByText("bravo.ctb");

    const left = fireEvent.drop(zone(), dragged([], ["text/plain"]));

    expect(left).toBe(true);
    expect(api.uploadFile).not.toHaveBeenCalled();
  });

  it("puts files dropped during an upload in line behind it", async () => {
    const releases: (() => void)[] = [];
    const sent: string[] = [];
    vi.spyOn(api, "uploadFile").mockImplementation((f: File) => {
      sent.push(f.name);
      return new Promise<void>((resolve) => releases.push(resolve));
    });
    const input = renderFiles();
    await screen.findByText("bravo.ctb");
    pickMany(input, [file("first.ctb")]);
    await waitFor(() => expect(sent).toEqual(["first.ctb"]));

    fireEvent.drop(zone(), dragged([file("second.ctb"), file("third.ctb")]));

    expect(sent).toEqual(["first.ctb"]);
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent(
        "2 more files waiting",
      ),
    );
    releases[0]();
    await waitFor(() => expect(sent).toEqual(["first.ctb", "second.ctb"]));
    releases[1]();
    await waitFor(() =>
      expect(sent).toEqual(["first.ctb", "second.ctb", "third.ctb"]),
    );
    releases[2]();
  });
});

describe("making room", () => {
  const room = {
    free_bytes: 10,
    total_bytes: 1000,
    is_short: true,
    short_by_bytes: 90,
    files: [],
  };

  it("is offered on the page where room is short", async () => {
    vi.spyOn(api, "tidying").mockResolvedValue(room);
    renderFiles();
    expect(await screen.findByText(/Little room is left/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Make room" }));
    expect(
      await screen.findByRole("dialog", { name: "Make room on the drive" }),
    ).toBeInTheDocument();
  });

  it("is in the menu at any time", async () => {
    vi.spyOn(api, "tidying").mockResolvedValue({ ...room, is_short: false });
    renderFiles();
    await screen.findByText("bravo.ctb");
    expect(screen.queryByText(/Little room is left/)).toBeNull();
    fireEvent.click(fromMore("Make room"));
    expect(
      await screen.findByRole("dialog", { name: "Make room on the drive" }),
    ).toBeInTheDocument();
  });
});
