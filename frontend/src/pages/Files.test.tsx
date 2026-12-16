import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { toast } from "@/components/ui/sonner";
import { api } from "@/lib/api";
import Files from "./Files";

function renderFiles() {
  const { container } = render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <Files />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return container.querySelector<HTMLInputElement>('input[type="file"]')!;
}

/** Picks a file, and returns a spy that sees the input being cleared. */
function pickFile(input: HTMLInputElement, ...files: File[]) {
  const setValue = vi.fn();
  Object.defineProperty(input, "files", { value: files, configurable: true });
  Object.defineProperty(input, "value", {
    get: () => "",
    set: setValue,
    configurable: true,
  });
  fireEvent.change(input);
  return setValue;
}

describe("Files upload", () => {
  const file = new File(["model"], "xyz.ctb");

  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(api, "listFiles").mockResolvedValue({
      files: [],
      directories: [],
    });
  });

  it("uploads to the current folder and refreshes the list", async () => {
    const upload = vi.spyOn(api, "uploadFile").mockResolvedValue();
    const input = renderFiles();
    await screen.findByText(/No files found/);

    const cleared = pickFile(input, file);

    await waitFor(() => expect(api.listFiles).toHaveBeenCalledTimes(2));
    expect(upload).toHaveBeenCalledWith(file, ".");
    expect(cleared).toHaveBeenCalledWith("");
  });

  it("does nothing when the file picker is cancelled", () => {
    const upload = vi.spyOn(api, "uploadFile").mockResolvedValue();

    pickFile(renderFiles());

    expect(upload).not.toHaveBeenCalled();
  });

  it("reports a failed upload and lets the same file be picked again", async () => {
    vi.spyOn(api, "uploadFile").mockRejectedValue(
      new Error("Upload failed: 500"),
    );
    const error = vi.spyOn(toast, "error");
    const input = renderFiles();

    const cleared = pickFile(input, file);

    await waitFor(() =>
      expect(error).toHaveBeenCalledWith("Could not upload xyz.ctb", {
        description: "Upload failed: 500",
      }),
    );
    expect(cleared).toHaveBeenCalledWith("");
    expect(screen.getByRole("button", { name: "Upload" })).toBeEnabled();
  });
});

function fileEntry(
  filename: string,
  size_bytes: number,
  last_modified: number,
) {
  return {
    filename,
    path: filename,
    can_be_printed: true,
    size_bytes,
    last_modified,
  };
}

/** Folder and file names in the order the page shows them. */
async function shownNames() {
  await screen.findByText("b.ctb");
  return screen
    .getAllByRole("button")
    .map((b) => b.textContent ?? "")
    .filter((t) => /^(dir-|[a-z._]+\.ctb)/.test(t))
    .map((t) => t.match(/^(dir-\w+|[a-z._]+\.ctb)/)![0]);
}

describe("Files sorting", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
    // Newest first, as the server sends it.
    vi.spyOn(api, "listFiles").mockResolvedValue({
      directories: [
        { dirname: "dir-b", last_modified: 20 },
        { dirname: "dir-a", last_modified: 10 },
      ],
      files: [
        fileEntry("b.ctb", 100, 30),
        fileEntry("._c.ctb", 300, 20),
        fileEntry("a.ctb", 200, 10),
      ],
    });
  });

  it("shows the server order until the user picks another", async () => {
    renderFiles();

    expect(await shownNames()).toEqual([
      "dir-b",
      "dir-a",
      "b.ctb",
      "._c.ctb",
      "a.ctb",
    ]);
    expect(screen.getByRole("combobox", { name: "Sort files" })).toHaveValue(
      "modified-desc",
    );
  });

  it("keeps folders above files in every order and remembers the choice", async () => {
    renderFiles();
    await shownNames();

    fireEvent.change(screen.getByRole("combobox", { name: "Sort files" }), {
      target: { value: "size-desc" },
    });
    expect(await shownNames()).toEqual([
      "dir-a",
      "dir-b",
      "._c.ctb",
      "a.ctb",
      "b.ctb",
    ]);

    fireEvent.change(screen.getByRole("combobox", { name: "Sort files" }), {
      target: { value: "name-asc" },
    });
    expect(await shownNames()).toEqual([
      "dir-a",
      "dir-b",
      "._c.ctb",
      "a.ctb",
      "b.ctb",
    ]);

    cleanup();
    renderFiles();
    expect(screen.getByRole("combobox", { name: "Sort files" })).toHaveValue(
      "name-asc",
    );
    expect(await shownNames()).toEqual([
      "dir-a",
      "dir-b",
      "._c.ctb",
      "a.ctb",
      "b.ctb",
    ]);
  });

  it("hides dotfiles when asked, and remembers it", async () => {
    renderFiles();
    await shownNames();

    fireEvent.click(screen.getByRole("button", { name: /Hide hidden files/ }));
    expect(await shownNames()).toEqual(["dir-b", "dir-a", "b.ctb", "a.ctb"]);

    cleanup();
    renderFiles();
    expect(await shownNames()).toEqual(["dir-b", "dir-a", "b.ctb", "a.ctb"]);
    expect(
      screen.getByRole("button", { name: /Hide hidden files/ }),
    ).toHaveAttribute("aria-pressed", "true");
  });
});

function deferred() {
  let resolve!: () => void;
  let reject!: (err: Error) => void;
  const promise = new Promise<void>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function dragEvent(...files: File[]) {
  return { dataTransfer: { types: ["Files"], files, dropEffect: "none" } };
}

describe("Files list rows", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it("shows size, print time and whether a file can be printed", async () => {
    vi.spyOn(api, "listFiles").mockResolvedValue({
      directories: [],
      files: [
        {
          filename: "model.ctb",
          path: "model.ctb",
          can_be_printed: true,
          print_time_secs: 5400,
          size_bytes: 2 * 1024 * 1024,
          last_modified: 1_700_000_000,
        },
        {
          filename: "notes.txt",
          path: "notes.txt",
          can_be_printed: false,
          size_bytes: 6,
          last_modified: 1_700_000_000,
        },
      ],
    });
    renderFiles();

    const model = await screen.findByRole("button", { name: /model\.ctb/ });
    expect(model).toHaveTextContent("2.0 MB");
    expect(model).toHaveTextContent("1h 30m");
    expect(model).toHaveTextContent("print");

    const notes = screen.getByRole("button", { name: /notes\.txt/ });
    expect(notes).toHaveTextContent("6 B");
    expect(notes).not.toHaveTextContent("print");
  });
});

describe("Files drag and drop", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
    vi.spyOn(api, "listFiles").mockResolvedValue({
      files: [],
      directories: [],
    });
  });

  it("highlights the list while files are dragged over the page", async () => {
    renderFiles();
    await screen.findByText(/No files found/);
    const page = screen.getByTestId("files-page");

    fireEvent.dragEnter(page, dragEvent());
    expect(screen.getByText(/Drop files to upload to/)).toBeInTheDocument();

    fireEvent.dragLeave(page, dragEvent());
    expect(screen.queryByText(/Drop files to upload to/)).toBeNull();
  });

  it("lets files be dropped, and leaves other drags to the browser", async () => {
    renderFiles();
    await screen.findByText(/No files found/);
    const page = screen.getByTestId("files-page");

    const withFiles = dragEvent();
    expect(fireEvent.dragOver(page, withFiles)).toBe(false);
    expect(withFiles.dataTransfer.dropEffect).toBe("copy");

    expect(
      fireEvent.dragOver(page, {
        dataTransfer: { types: ["text/plain"], files: [] },
      }),
    ).toBe(true);
  });

  it("uploads into the folder being viewed", async () => {
    vi.mocked(api.listFiles).mockImplementation(async (path = ".") =>
      path === "."
        ? { directories: [{ dirname: "models" }], files: [] }
        : { directories: [], files: [] },
    );
    const upload = vi.spyOn(api, "uploadFile").mockResolvedValue();
    renderFiles();
    fireEvent.click(await screen.findByRole("button", { name: "models" }));
    await screen.findByText(/No files found/);
    const page = screen.getByTestId("files-page");
    const file = new File(["model"], "part.ctb");

    fireEvent.dragEnter(page, dragEvent(file));
    expect(screen.getByText("/models", { selector: "span" })).toBeVisible();
    fireEvent.drop(page, dragEvent(file));

    await waitFor(() => expect(upload).toHaveBeenCalledWith(file, "models"));
  });

  it("ignores a drag that carries no files", async () => {
    renderFiles();
    await screen.findByText(/No files found/);

    fireEvent.dragEnter(screen.getByTestId("files-page"), {
      dataTransfer: { types: ["text/plain"], files: [] },
    });

    expect(screen.queryByText(/Drop files to upload to/)).toBeNull();
  });

  it("uploads dropped files one after another", async () => {
    const first = deferred();
    const second = deferred();
    const upload = vi
      .spyOn(api, "uploadFile")
      .mockReturnValueOnce(first.promise)
      .mockReturnValueOnce(second.promise);
    const success = vi.spyOn(toast, "success");
    renderFiles();
    await screen.findByText(/No files found/);
    const page = screen.getByTestId("files-page");
    const a = new File(["a"], "a.ctb");
    const b = new File(["b"], "b.ctb");

    fireEvent.dragEnter(page, dragEvent(a, b));
    fireEvent.drop(page, dragEvent(a, b));

    expect(screen.queryByText(/Drop files to upload to/)).toBeNull();
    await waitFor(() => expect(upload).toHaveBeenCalledTimes(1));
    expect(upload).toHaveBeenLastCalledWith(a, ".");
    expect(
      screen.getByRole("button", { name: /Uploading… \(1 waiting\)/ }),
    ).toBeDisabled();

    first.resolve();
    await waitFor(() => expect(upload).toHaveBeenCalledTimes(2));
    expect(upload).toHaveBeenLastCalledWith(b, ".");
    expect(success).toHaveBeenCalledWith("a.ctb uploaded");

    second.resolve();
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Upload" })).toBeEnabled(),
    );
    expect(success).toHaveBeenCalledWith("b.ctb uploaded");
  });

  it("reports a rejected file and still uploads the rest", async () => {
    const upload = vi
      .spyOn(api, "uploadFile")
      .mockRejectedValueOnce(new Error("Upload failed: 400"))
      .mockResolvedValueOnce();
    const error = vi.spyOn(toast, "error");
    const success = vi.spyOn(toast, "success");
    renderFiles();
    await screen.findByText(/No files found/);
    const stl = new File(["solid"], "model.stl");
    const ctb = new File(["model"], "model.ctb");

    fireEvent.drop(screen.getByTestId("files-page"), dragEvent(stl, ctb));

    await waitFor(() =>
      expect(error).toHaveBeenCalledWith("Could not upload model.stl", {
        description: "Upload failed: 400",
      }),
    );
    await waitFor(() =>
      expect(success).toHaveBeenCalledWith("model.ctb uploaded"),
    );
    expect(upload).toHaveBeenCalledTimes(2);
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Upload" })).toBeEnabled(),
    );
  });
});
