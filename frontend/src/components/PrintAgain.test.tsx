import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { PrintAgain } from "@/components/PrintAgain";
import { UploadProvider } from "@/components/UploadProvider";
import { api, type PrintedFile } from "@/lib/api";
import { LanguageProvider } from "@/lib/i18n";
import Files from "@/pages/Files";

// Midday UTC: the same calendar day in every time zone worth testing.
const DAY = Date.UTC(2026, 2, 14, 12, 0, 0) / 1000;

function printed(
  path: string,
  counts: Partial<PrintedFile["prints"]> = { completed: 1 },
): PrintedFile {
  return {
    filename: path.split("/").pop()!,
    path,
    can_be_printed: true,
    size_bytes: 2048,
    last_modified: DAY - 1000,
    prints: {
      completed: 0,
      stopped: 0,
      unknown: 0,
      last_outcome: "completed",
      last_end_time: DAY,
      ...counts,
    },
  };
}

function show(page: React.ReactNode, address = "/") {
  return render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter initialEntries={[address]}>
        <LanguageProvider>
          <UploadProvider>{page}</UploadProvider>
        </LanguageProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const names = () =>
  screen.getAllByRole("listitem").map((item) => item.textContent);

beforeEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
  vi.spyOn(api, "beforePrint").mockResolvedValue({
    question: null,
    later: null,
  });
  vi.spyOn(api, "listFiles").mockResolvedValue({
    directories: [{ dirname: "Dragons" }],
    files: [
      { filename: "Épée.ctb", path: "Épée.ctb", can_be_printed: true },
      { filename: "notes.txt", path: "notes.txt", can_be_printed: false },
    ],
  });
});

/** Which files are shown: one press, and it is said which. */
const filterBy = (name: string) => {
  const filters = within(screen.getByRole("group", { name: "Show" }));
  fireEvent.click(filters.getByRole("button", { name }));
  expect(
    filters
      .getAllByRole("button", { pressed: true })
      .map((button) => button.textContent),
  ).toEqual([name]);
};

describe("PrintAgain", () => {
  it("shows the last three, and opens one to print it", async () => {
    const files = ["sub/a.ctb", "b.ctb", "c.ctb", "d.ctb", "e.ctb"].map(
      (path) => printed(path, { completed: 3, stopped: 1 }),
    );
    vi.spyOn(api, "printedFiles").mockResolvedValue({ files });
    const details = vi
      .spyOn(api, "fileDetails")
      .mockRejectedValue(new Error("unread"));
    const start = vi.spyOn(api, "printerCommand").mockResolvedValue(undefined);
    show(<PrintAgain atRest lastEnd={1} />);
    const region = await screen.findByRole("region", { name: "Print again" });
    expect(api.printedFiles).toHaveBeenCalledWith(4);
    expect(within(region).getAllByRole("listitem")).toHaveLength(3);
    expect(within(region).getByRole("link")).toHaveAttribute(
      "href",
      "/files?show=recent",
    );
    const first = within(region).getByRole("button", { name: /^a\s*4/ });
    // Without what nearly all names end with, which is one press away.
    expect(first).not.toHaveTextContent("ctb");
    expect(first).toHaveAttribute("title", "a.ctb");
    expect(first).toHaveTextContent("4 times");
    fireEvent.click(first);
    // Straight to the question: the file was chosen.
    const dialog = await screen.findByRole("dialog", { name: "Print a.ctb?" });
    expect(details).toHaveBeenCalledWith("sub/a.ctb");
    // Nothing prints before it is asked for.
    expect(start).not.toHaveBeenCalled();
    const yes = within(dialog).getByRole("button", { name: "Yes, print" });
    await waitFor(() =>
      expect(yes).not.toHaveAttribute("aria-disabled", "true"),
    );
    fireEvent.click(yes);
    expect(start).toHaveBeenCalledWith(
      "start_print",
      "sub/a.ctb",
      undefined,
      undefined,
      undefined,
      undefined,
    );
  });

  it("asks again when another print has ended", async () => {
    const asked = vi
      .spyOn(api, "printedFiles")
      .mockResolvedValue({ files: [printed("before.ctb")] });
    function Dashboard() {
      const [end, setEnd] = useState(1);
      return (
        <>
          <button onClick={() => setEnd(2)}>ended</button>
          <PrintAgain atRest lastEnd={end} />
        </>
      );
    }
    show(<Dashboard />);
    await screen.findByText("before");
    let answer = (_: { files: PrintedFile[] }) => {};
    asked.mockReturnValue(new Promise((resolve) => (answer = resolve)));
    fireEvent.click(screen.getByText("ended"));
    // The list there was stays until the new one is in.
    expect(screen.getByText("before")).toBeInTheDocument();
    answer({ files: [printed("just-ended.ctb"), printed("before.ctb")] });
    expect(await screen.findByText("just-ended")).toBeInTheDocument();
  });

  it("has no way to more where all are shown", async () => {
    vi.spyOn(api, "printedFiles").mockResolvedValue({
      files: [printed("a.ctb")],
    });
    show(<PrintAgain atRest lastEnd={1} />);
    await screen.findByRole("region", { name: "Print again" });
    expect(screen.queryByRole("link")).toBeNull();
  });

  it("is not there with nothing to show", async () => {
    const asked = vi
      .spyOn(api, "printedFiles")
      .mockResolvedValueOnce({ files: [] })
      .mockRejectedValueOnce(new Error("no"));
    for (const _ of [1, 2]) {
      const { container, unmount } = show(<PrintAgain atRest lastEnd={1} />);
      await vi.waitFor(() => expect(asked).toHaveBeenCalled());
      await Promise.resolve();
      expect(container.querySelector("section")).toBeNull();
      asked.mockClear();
      unmount();
    }
  });

  it("puts a shape in grey where there is no picture", async () => {
    vi.spyOn(api, "printedFiles").mockResolvedValue({
      files: [printed("a.ctb")],
    });
    const { container } = show(<PrintAgain atRest lastEnd={1} />);
    await screen.findByRole("region", { name: "Print again" });
    const image = container.querySelector("img")!;
    expect(image.getAttribute("src")).toContain("while_printing=0");
    fireEvent.error(image);
    expect(container.querySelector("img")).toBeNull();
    const shape = container.querySelector("[data-tower]")!;
    expect(shape.querySelector("[data-reached]")).toHaveStyle({
      clipPath: "inset(100.0% 0 0 0)",
    });
  });
});

describe("the files printed before, on the page of files", () => {
  beforeEach(() => {
    vi.spyOn(api, "printedFiles").mockResolvedValue({
      files: [
        printed("last.ctb"),
        printed("twice.ctb", { completed: 1, unknown: 1 }),
        printed("sub/often.ctb", { completed: 4, stopped: 1 }),
      ],
    });
  });

  it("shows them by the last print, or by how often", async () => {
    show(<Files />, "/files?show=recent");
    await screen.findByRole("button", { name: /last\.ctb/ });
    expect(api.listFiles).not.toHaveBeenCalled();
    expect(names()).toHaveLength(3);
    // The order of a folder is not theirs.
    expect(screen.queryByLabelText("Sort by")).toBeNull();
    expect(screen.queryByRole("button", { name: "New folder" })).toBeNull();

    filterBy("Frequent");
    // Once is not often.
    expect(names()).toHaveLength(2);
    expect(names()[0]).toContain("sub/often.ctb");

    filterBy("All");
    expect(await screen.findByText("Épée.ctb")).toBeInTheDocument();
    expect(screen.getByLabelText("Sort by")).toBeInTheDocument();
  });

  it("says so where there is none", async () => {
    vi.mocked(api.printedFiles).mockResolvedValue({ files: [] });
    show(<Files />, "/files?show=frequent");
    expect(
      await screen.findByText("No file was printed more than once yet."),
    ).toBeInTheDocument();
    filterBy("Recent");
    expect(
      screen.getByText(/None of the files here has been printed yet/),
    ).toBeInTheDocument();
  });

  it("finds a name by a part of it, whatever its case and accents", async () => {
    show(<Files />);
    await screen.findByText("Épée.ctb");
    const search = screen.getByRole("searchbox", { name: "Find a name" });
    fireEvent.change(search, { target: { value: " EPEE" } });
    expect(screen.queryByText("notes.txt")).toBeNull();
    expect(screen.queryByText("Dragons")).toBeNull();
    expect(screen.getByText("Épée.ctb")).toBeInTheDocument();
    expect(document.querySelector('[aria-live="polite"]')).toHaveTextContent(
      "Names found: 1",
    );
    fireEvent.change(search, { target: { value: "drag" } });
    expect(document.querySelector('[aria-live="polite"]')).toHaveTextContent(
      "Names found: 1",
    );
    fireEvent.change(search, { target: { value: "zzz" } });
    expect(
      within(screen.getByRole("region")).getByText(
        "No name here has that in it.",
      ),
    ).toBeInTheDocument();
    // What was looked for in one folder is not in the next.
    fireEvent.change(search, { target: { value: "drag" } });
    fireEvent.click(screen.getByText("Dragons"));
    expect(search).toHaveValue("");
  });

  it("looks for a name among them too, and says what it finds", async () => {
    show(<Files />, "/files?show=recent");
    await screen.findByRole("button", { name: /last\.ctb/ });
    const search = screen.getByRole("searchbox");
    const said = () => [
      document.querySelector('[aria-live="polite"]')!.textContent,
    ];
    expect(said()).toEqual([""]);
    // By its folder too, which is shown.
    fireEvent.change(search, { target: { value: "SUB" } });
    expect(names()).toHaveLength(1);
    expect(said()).toEqual(["Names found: 1"]);
    fireEvent.change(search, { target: { value: "zzz" } });
    expect(said()).toEqual(["No name here has that in it."]);
  });

  it("is asked for again once a file was sent or deleted", async () => {
    vi.spyOn(api, "uploadFile").mockResolvedValue(undefined);
    vi.spyOn(api, "deleteFile").mockResolvedValue(undefined);
    vi.spyOn(api, "fileDetails").mockReturnValue(new Promise(() => {}));
    const { container } = show(<Files />, "/files?show=recent");
    await screen.findByRole("button", { name: /last\.ctb/ });
    const asked = vi.mocked(api.printedFiles);
    asked.mockClear();
    fireEvent.change(container.querySelector("input[type=file]")!, {
      target: { files: [new File(["x"], "last.ctb")] },
    });
    await vi.waitFor(() => expect(asked).toHaveBeenCalled());
    asked.mockClear();
    fireEvent.click(screen.getByRole("button", { name: /last\.ctb/ }));
    fireEvent.click(
      await screen.findByRole("button", { name: "More actions" }),
    );
    fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    fireEvent.click(
      await screen.findByRole("button", { name: "Delete the file" }),
    );
    await vi.waitFor(() => expect(asked).toHaveBeenCalled());
  });

  it("says when one was changed since its last print", async () => {
    const prints = printed("a.ctb").prints;
    vi.spyOn(api, "fileDetails").mockResolvedValue({
      filename: "last.ctb",
      path: "last.ctb",
      bed_size_mm: [1, 1, 1],
      height_mm: 20,
      layer_count: 400,
      layer_height_mm: 0.05,
      resolution: [1, 1],
      print_time_secs: 60,
      resin_volume_ml: null,
      resin_weight_g: null,
      resin_cost: null,
      resin_currency: null,
      misfit: null,
      vat_ml: null,
      adhesion_check: null,
      too_tall_mm: null,
      inside: { done: true, found: null, layer: null },
      prints,
    });
    for (const [modified, said] of [
      [DAY - 1, false],
      [DAY + 1, true],
    ] as const) {
      vi.mocked(api.printedFiles).mockResolvedValue({
        files: [{ ...printed("last.ctb"), last_modified: modified }],
      });
      const { unmount } = show(<Files />, "/files?show=recent");
      fireEvent.click(await screen.findByRole("button", { name: /last/ }));
      const dialog = await screen.findByRole("dialog");
      expect(await within(dialog).findByText(/Completed: 1/)).toBeVisible();
      expect(within(dialog).queryByText(/changed since/) !== null).toBe(said);
      unmount();
    }
  });
});
