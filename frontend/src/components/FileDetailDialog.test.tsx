import { describe, it, expect, vi, beforeEach } from "vitest";
import {
  render,
  screen,
  fireEvent,
  waitFor,
  act,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { FileDetailDialog } from "./FileDetailDialog";
import {
  api,
  ApiError,
  type FileDetailsResponse,
  type WarmthQuestion,
} from "@/lib/api";
import { AccessContext, type AccessState } from "@/lib/access";
import { toast } from "@/components/ui/sonner";

vi.mock("@/components/ui/sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));

const file = {
  filename: "model.txt",
  path: "model.txt",
  can_be_printed: false,
};

const otherFile = {
  filename: "precious.txt",
  path: "precious.txt",
  can_be_printed: false,
};

const queryClient = new QueryClient();

function dialogFor(shown: typeof file, onOpenChange: () => void) {
  return (
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <FileDetailDialog
          file={shown}
          open={true}
          onOpenChange={onOpenChange}
        />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

function renderDialog(onOpenChange = vi.fn()) {
  const { rerender } = render(dialogFor(file, onOpenChange));
  // Shows another file in the same dialog, as picking one in the list does.
  showOther = () => rerender(dialogFor(otherFile, onOpenChange));
  return onOpenChange;
}

let showOther: () => void;

/** Ask to delete the file on screen and say yes to the question. */
async function deleteConfirmed() {
  fireEvent.click(screen.getByRole("button", { name: "Delete" }));
  fireEvent.click(
    await screen.findByRole("button", { name: "Delete the file" }),
  );
}

const printable = {
  filename: "dragon.ctb",
  path: "dragon.ctb",
  can_be_printed: true,
};

/** What a file that says nothing of its resin, and fits, is given with. */
const plain = {
  resin_volume_ml: null,
  resin_weight_g: null,
  resin_cost: null,
  resin_currency: null,
  misfit: null,
  vat_ml: null,
  adhesion_check: null,
  prints: null,
};

describe("FileDetailDialog", () => {
  beforeEach(() => {
    queryClient.clear();
    vi.restoreAllMocks();
    vi.mocked(toast.error).mockClear();
    vi.mocked(toast.success).mockClear();
  });

  it("says which resin is in the vat, of a file that can be printed", async () => {
    vi.spyOn(api, "fileDetails").mockReturnValue(new Promise(() => {}));
    vi.spyOn(api, "resins").mockResolvedValue({
      resins: [{ name: "Aqua", colour: "#00c8c8" }],
      in_vat: "Aqua",
    });
    render(dialogFor(printable, vi.fn()));
    expect(
      await screen.findByRole("combobox", { name: "Resin in the vat" }),
    ).toBeVisible();
  });

  it("closes once the file has another name", async () => {
    vi.spyOn(api, "folders").mockResolvedValue({ folders: [] });
    vi.spyOn(api, "move").mockResolvedValue({ path: "other.txt" });
    const onOpenChange = renderDialog();
    fireEvent.click(screen.getByRole("button", { name: "Rename or move" }));
    fireEvent.change(await screen.findByRole("textbox", { name: "Name" }), {
      target: { value: "other" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
    expect(vi.mocked(api.move).mock.calls[0][0]).toBe("model.txt");
  });

  it("closes once the file is deleted", async () => {
    vi.spyOn(api, "deleteFile").mockResolvedValue();
    const onOpenChange = renderDialog();

    await deleteConfirmed();

    await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
    expect(api.deleteFile).toHaveBeenCalledWith("model.txt", {
      ignoreUnreachablePrinter: false,
    });
    expect(toast.error).not.toHaveBeenCalled();
  });

  it("refreshes the file list once the file is deleted", async () => {
    vi.spyOn(api, "deleteFile").mockResolvedValue();
    const refresh = vi.spyOn(queryClient, "invalidateQueries");
    const onOpenChange = renderDialog();

    await deleteConfirmed();

    await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
    expect(refresh).toHaveBeenCalledWith({ queryKey: ["files"] });
  });

  it("leaves it to the form to say that the session is over", async () => {
    const sent = vi
      .spyOn(api, "deleteFile")
      .mockRejectedValue(
        new ApiError(
          401,
          "Sign in with Mariner's password first.",
          "login_required",
        ),
      );
    renderDialog();
    await deleteConfirmed();
    await waitFor(() => expect(sent).toHaveBeenCalled());
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(toast.error).not.toHaveBeenCalled();
  });

  it("shows why a deletion was refused and stays open", async () => {
    vi.spyOn(api, "deleteFile").mockRejectedValue(
      new ApiError(
        409,
        "model.txt is in use by the print in progress.",
        "file_in_use",
      ),
    );
    const onOpenChange = renderDialog();

    await deleteConfirmed();

    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(
        "model.txt is in use by the print in progress.",
      ),
    );
    expect(onOpenChange).not.toHaveBeenCalled();
  });

  describe("when the printer does not answer", () => {
    const refusal = new ApiError(
      409,
      "The printer is not answering.",
      "printer_not_answering",
      "Printer Not Answering",
      true,
    );

    it("asks before deleting anyway", async () => {
      vi.spyOn(api, "deleteFile").mockRejectedValue(refusal);
      const onOpenChange = renderDialog();

      await deleteConfirmed();

      expect(await screen.findByText("Delete anyway")).toBeTruthy();
      expect(screen.getByText("The printer is not answering.")).toBeTruthy();
      expect(api.deleteFile).toHaveBeenCalledTimes(1);
      expect(toast.error).not.toHaveBeenCalled();
      expect(onOpenChange).not.toHaveBeenCalled();
    });

    it("deletes with the override once confirmed", async () => {
      vi.spyOn(api, "deleteFile")
        .mockRejectedValueOnce(refusal)
        .mockResolvedValueOnce();
      const onOpenChange = renderDialog();

      await deleteConfirmed();
      fireEvent.click(await screen.findByText("Delete anyway"));

      await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
      expect(api.deleteFile).toHaveBeenLastCalledWith("model.txt", {
        ignoreUnreachablePrinter: true,
      });
    });

    it("deletes nothing when the user backs out", async () => {
      vi.spyOn(api, "deleteFile").mockRejectedValue(refusal);
      const onOpenChange = renderDialog();

      await deleteConfirmed();
      fireEvent.click(await screen.findByText("Cancel"));

      await waitFor(() =>
        expect(screen.queryByText("Delete anyway")).toBeNull(),
      );
      expect(api.deleteFile).toHaveBeenCalledTimes(1);
      expect(onOpenChange).not.toHaveBeenCalled();
    });

    it("drops the question when another file is shown", async () => {
      vi.spyOn(api, "deleteFile")
        .mockRejectedValueOnce(refusal)
        .mockResolvedValue();
      renderDialog();

      await deleteConfirmed();
      await screen.findByText("Delete anyway");
      showOther();

      // The question went away with the file it was about.
      await waitFor(() =>
        expect(screen.queryByText("Delete anyway")).toBeNull(),
      );
      expect(api.deleteFile).toHaveBeenCalledTimes(1);
    });

    it("does not ask about a file the user has moved on from", async () => {
      // The printer takes seconds to give up on; the answer comes late.
      let refuse: (error: ApiError) => void = () => {};
      vi.spyOn(api, "deleteFile").mockReturnValue(
        new Promise<void>((_, reject) => {
          refuse = reject;
        }),
      );
      const onOpenChange = renderDialog();

      await deleteConfirmed();
      showOther();
      refuse(refusal);

      await waitFor(() =>
        expect(toast.error).toHaveBeenCalledWith(
          "The printer is not answering.",
        ),
      );
      expect(screen.queryByText("Delete anyway")).toBeNull();
      expect(api.deleteFile).toHaveBeenCalledTimes(1);
      expect(onOpenChange).not.toHaveBeenCalled();
    });

    it("leaves the dialog of another file open when a deletion ends late", async () => {
      let finish: () => void = () => {};
      vi.spyOn(api, "deleteFile").mockReturnValue(
        new Promise<void>((resolve) => {
          finish = resolve;
        }),
      );
      const onOpenChange = renderDialog();

      await deleteConfirmed();
      showOther();
      finish();

      await waitFor(() => expect(api.deleteFile).toHaveBeenCalledTimes(1));
      await Promise.resolve();
      expect(onOpenChange).not.toHaveBeenCalled();
    });

    it("does not ask twice about the same deletion", async () => {
      // The printer is still silent when the confirmed deletion is made,
      // and the server says so again.
      vi.spyOn(api, "deleteFile").mockRejectedValue(refusal);
      renderDialog();

      await deleteConfirmed();
      fireEvent.click(await screen.findByText("Delete anyway"));

      await waitFor(() =>
        expect(toast.error).toHaveBeenCalledWith(
          "The printer is not answering.",
        ),
      );
      expect(screen.queryByText("Delete anyway")).toBeNull();
      expect(api.deleteFile).toHaveBeenCalledTimes(2);
    });

    it("shows why the confirmed deletion was refused after all", async () => {
      vi.spyOn(api, "deleteFile")
        .mockRejectedValueOnce(refusal)
        .mockRejectedValueOnce(
          new ApiError(409, "model.txt is being printed.", "file_in_use"),
        );
      const onOpenChange = renderDialog();

      await deleteConfirmed();
      fireEvent.click(await screen.findByText("Delete anyway"));

      await waitFor(() =>
        expect(toast.error).toHaveBeenCalledWith("model.txt is being printed."),
      );
      expect(screen.queryByText("Delete anyway")).toBeNull();
      expect(onOpenChange).not.toHaveBeenCalled();
    });
  });

  describe("before deleting", () => {
    it("asks, naming the file", async () => {
      vi.spyOn(api, "deleteFile").mockResolvedValue();
      renderDialog();

      fireEvent.click(screen.getByRole("button", { name: "Delete" }));

      const question = await screen.findByRole("dialog", {
        name: "Delete this file?",
      });
      expect(question).toHaveTextContent("model.txt will be deleted for good.");
      // Nothing is deleted by the first press.
      expect(api.deleteFile).not.toHaveBeenCalled();
    });

    it("deletes nothing when the reader backs out", async () => {
      vi.spyOn(api, "deleteFile").mockResolvedValue();
      const onOpenChange = renderDialog();

      fireEvent.click(screen.getByRole("button", { name: "Delete" }));
      await screen.findByRole("dialog", { name: "Delete this file?" });
      fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

      await waitFor(() =>
        expect(screen.queryByText("Delete this file?")).toBeNull(),
      );
      expect(api.deleteFile).not.toHaveBeenCalled();
      // The file's own dialog stays.
      expect(onOpenChange).not.toHaveBeenCalled();
    });

    it("says that the file was deleted", async () => {
      vi.spyOn(api, "deleteFile").mockResolvedValue();
      renderDialog();

      await deleteConfirmed();

      await waitFor(() =>
        expect(toast.success).toHaveBeenCalledWith("model.txt deleted"),
      );
    });

    it("deletes once however often the button is pressed", async () => {
      let done: () => void = () => {};
      vi.spyOn(api, "deleteFile").mockReturnValue(
        new Promise<void>((resolve) => (done = resolve)),
      );
      renderDialog();

      await deleteConfirmed();
      const waiting = await screen.findByRole("button", { name: "Deleting…" });
      expect(waiting).toHaveAttribute("aria-disabled", "true");
      fireEvent.click(waiting);

      expect(api.deleteFile).toHaveBeenCalledTimes(1);
      done();
    });
  });

  it("warns when the film will have done its time during the print", async () => {
    vi.spyOn(api, "upkeep").mockResolvedValue({
      parts: [
        {
          id: "film",
          used: 29500,
          secs: 0,
          total: 29500,
          unknown: 0,
          since: null,
          changed: false,
          can_undo: false,
          limit: 30000,
          due: false,
          while_printing: false,
          counted_to: null,
        },
      ],
    });
    vi.spyOn(api, "fileDetails").mockResolvedValue({
      filename: "dragon.ctb",
      path: "dragon.ctb",
      bed_size_mm: [68, 120, 150],
      height_mm: 42.5,
      layer_count: 850,
      layer_height_mm: 0.05,
      resolution: [1440, 2560],
      print_time_secs: 7200,
      ...plain,
    });
    render(dialogFor(printable, vi.fn()));
    expect(await screen.findByText(/will reach the 30,000/)).toBeVisible();
  });

  describe("starting a print", () => {
    function renderPrintable(
      onOpenChange = vi.fn(),
      more: Partial<FileDetailsResponse> = {},
    ) {
      vi.spyOn(api, "fileDetails").mockResolvedValue({
        filename: "dragon.ctb",
        path: "dragon.ctb",
        bed_size_mm: [68, 120, 150],
        height_mm: 42.5,
        layer_count: 850,
        layer_height_mm: 0.05,
        resolution: [1440, 2560],
        print_time_secs: 7200,
        ...plain,
        ...more,
      });
      render(dialogFor(printable, onOpenChange));
      return onOpenChange;
    }

    describe("when it is not warm enough", () => {
      const question: WarmthQuestion = {
        code: "too_cold",
        temperature: { degrees: 17.8, unit: "°C" },
        from: 22,
        to: 35,
        heats: true,
      };
      const asks = (more: Partial<WarmthQuestion> = {}) => {
        const asked = { ...question, ...more };
        vi.spyOn(api, "fileDetails").mockReturnValue(new Promise(() => {}));
        return vi
          .spyOn(api, "printerCommand")
          .mockResolvedValue()
          .mockRejectedValueOnce(
            new ApiError(
              409,
              "Cold.",
              asked.code,
              "Cold",
              false,
              undefined,
              undefined,
              asked,
            ),
          );
      };
      const showIt = (fromInternet = false) => {
        const onOpenChange = vi.fn();
        render(
          <AccessContext.Provider value={{ fromInternet } as AccessState}>
            {dialogFor(printable, onOpenChange)}
          </AccessContext.Provider>,
        );
        fireEvent.click(screen.getByRole("button", { name: "Start print" }));
        return onOpenChange;
      };

      it("asks whether to heat first, and says what is to be ready", async () => {
        const print = asks();
        const onOpenChange = showIt();
        const asked = await screen.findByRole("dialog", {
          name: "The temperature is 17.8\u00a0°C",
        });
        expect(asked).toHaveTextContent("below the 22 °C you set");
        expect(asked).toHaveTextContent("is the plate clear");
        expect(toast.error).not.toHaveBeenCalled();
        fireEvent.click(
          screen.getByRole("button", { name: "Heat, then print" }),
        );
        await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
        expect(print.mock.calls.map((call) => call[3])).toEqual([
          undefined,
          "wait",
        ]);
        expect(toast.success).toHaveBeenCalledWith(
          "The print starts once it is warm enough",
        );
      });

      it("prints at once if that is what is wanted, or not at all", async () => {
        const print = asks({ heats: false });
        const onOpenChange = showIt();
        await screen.findByRole("button", { name: "Wait, then print" });
        fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
        expect(print).toHaveBeenCalledTimes(1);
        expect(onOpenChange).not.toHaveBeenCalled();
        print.mockRejectedValueOnce(
          new ApiError(
            409,
            "Cold.",
            "too_cold",
            "Cold",
            false,
            undefined,
            undefined,
            question,
          ),
        );
        fireEvent.click(
          await screen.findByRole("button", { name: "Start print" }),
        );
        fireEvent.click(
          await screen.findByRole("button", { name: "Print now" }),
        );
        await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
        expect(print.mock.lastCall?.[3]).toBe("ignore");
        expect(toast.success).toHaveBeenCalledWith("Print started");
      });

      it("asks nothing of a file that is no longer the one shown", async () => {
        const print = asks();
        let refuse = (_: Error) => {};
        print.mockReset();
        print.mockReturnValue(new Promise((_, no) => (refuse = no)));
        const other = {
          ...printable,
          path: "other.ctb",
          filename: "other.ctb",
        };
        const { rerender } = render(dialogFor(printable, vi.fn()));
        fireEvent.click(screen.getByRole("button", { name: "Start print" }));
        rerender(dialogFor(other, vi.fn()));
        await act(async () =>
          refuse(
            new ApiError(
              409,
              "Cold.",
              "too_cold",
              "Cold",
              false,
              undefined,
              undefined,
              question,
            ),
          ),
        );
        expect(screen.queryByRole("button", { name: "Print now" })).toBeNull();
      });

      it("takes the question back when another file is shown", async () => {
        asks();
        const view = render(
          <AccessContext.Provider
            value={{ fromInternet: false } as AccessState}
          >
            {dialogFor(printable, vi.fn())}
          </AccessContext.Provider>,
        );
        fireEvent.click(screen.getByRole("button", { name: "Start print" }));
        await screen.findByRole("button", { name: "Print now" });
        const other = {
          ...printable,
          path: "other.ctb",
          filename: "other.ctb",
        };
        view.rerender(
          <AccessContext.Provider
            value={{ fromInternet: false } as AccessState}
          >
            {dialogFor(other, vi.fn())}
          </AccessContext.Provider>,
        );
        await waitFor(() =>
          expect(
            screen.queryByRole("button", { name: "Print now" }),
          ).toBeNull(),
        );
      });

      it.each([
        ["too hot", { code: "too_hot" as const }, false],
        ["not known", { code: "temperature_unknown" as const }, false],
        ["asked from the Internet", {}, true],
      ])("does not offer to wait: %s", async (_, more, fromInternet) => {
        asks(more);
        showIt(fromInternet);
        await screen.findByRole("button", { name: "Print now" });
        expect(screen.queryByRole("button", { name: /then print/ })).toBeNull();
        expect(screen.queryByText(/is the plate clear/)).toBeNull();
      });
    });

    it("says that the print was started and closes", async () => {
      vi.spyOn(api, "printerCommand").mockResolvedValue();
      const onOpenChange = renderPrintable();

      fireEvent.click(screen.getByRole("button", { name: "Start print" }));

      await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
      expect(api.printerCommand).toHaveBeenCalledWith(
        "start_print",
        "dragon.ctb",
        undefined,
        undefined,
      );
      expect(toast.success).toHaveBeenCalledWith("Print started");
    });

    /** What the window shows under *label*. */
    const figure = (label: string) =>
      screen.queryByText(label)?.nextElementSibling?.textContent;

    it("says when it would end, and the resin it needs", async () => {
      vi.spyOn(Date, "now").mockReturnValue(
        new Date(2026, 0, 1, 12, 0).getTime(),
      );
      renderPrintable(vi.fn(), {
        resin_volume_ml: 42.5,
        resin_weight_g: 46.8,
        resin_cost: 1.8,
        resin_currency: "EUR",
      });

      await screen.findByText("Resin needed");
      expect(figure("Resin needed")).toBe("42.5\u00a0ml");
      expect(figure("Resin cost")).toBe("€1.80");
      expect(figure("Would end around")).toMatch(/^2:00\sPM/);
      expect(screen.getByRole("status")).toBeEmptyDOMElement();
    });

    it("moves the time it would end on while it is open", async () => {
      vi.useFakeTimers({ shouldAdvanceTime: true });
      try {
        vi.setSystemTime(new Date(2026, 0, 1, 12, 0));
        vi.spyOn(api, "fileDetails").mockResolvedValue({
          filename: "dragon.ctb",
          path: "dragon.ctb",
          bed_size_mm: [68, 120, 150],
          height_mm: 42.5,
          layer_count: 850,
          layer_height_mm: 0.05,
          resolution: [1440, 2560],
          print_time_secs: 7200,
          ...plain,
        });
        const dialog = (open: boolean) => (
          <QueryClientProvider client={queryClient}>
            <MemoryRouter>
              <FileDetailDialog
                file={printable}
                open={open}
                onOpenChange={vi.fn()}
              />
            </MemoryRouter>
          </QueryClientProvider>
        );
        const { rerender } = render(dialog(true));
        await screen.findByText("Would end around");
        expect(figure("Would end around")).toMatch(/^2:00\sPM/);

        await act(() => vi.advanceTimersByTimeAsync(5 * 60_000));
        expect(figure("Would end around")).toMatch(/^2:05\sPM/);

        // Opened again an hour later: at once, not at the next half minute.
        rerender(dialog(false));
        vi.setSystemTime(new Date(2026, 0, 1, 13, 0));
        rerender(dialog(true));
        await screen.findByText("Would end around");
        expect(figure("Would end around")).toMatch(/^3:00\sPM/);
      } finally {
        vi.useRealTimers();
      }
    });

    it("says nothing of what the file does not tell", async () => {
      renderPrintable(vi.fn(), { print_time_secs: 0 });

      await screen.findByText("850");
      expect(figure("Resin needed")).toBeUndefined();
      expect(figure("Resin cost")).toBeUndefined();
      expect(figure("Would end around")).toBeUndefined();
    });

    it("gives the weight where the volume is not known", async () => {
      renderPrintable(vi.fn(), { resin_weight_g: 46.8, resin_cost: 1.8 });

      await screen.findByText("Resin needed");
      expect(figure("Resin needed")).toBe("46.8\u00a0g");
      expect(figure("Resin cost")).toBe("1.80");
    });

    describe("the pause to check that the print holds", () => {
      const box = () =>
        screen.findByRole("checkbox", { name: "Pause to check that it holds" });
      const sent = async () => {
        fireEvent.click(screen.getByRole("button", { name: "Start print" }));
        await waitFor(() => expect(api.printerCommand).toHaveBeenCalled());
        return vi.mocked(api.printerCommand).mock.calls[0];
      };

      it.each([true, false])(
        "is as the settings say (%s), and left to them",
        async (setting) => {
          vi.spyOn(api, "printerCommand").mockResolvedValue();
          renderPrintable(vi.fn(), { adhesion_check: setting });

          expect((await box()) as HTMLInputElement).toHaveProperty(
            "checked",
            setting,
          );
          expect(await sent()).toEqual([
            "start_print",
            "dragon.ctb",
            undefined,
            undefined,
          ]);
        },
      );

      it.each([true, false])(
        "can be changed from %s for this print",
        async (setting) => {
          vi.spyOn(api, "printerCommand").mockResolvedValue();
          renderPrintable(vi.fn(), { adhesion_check: setting });

          fireEvent.click(await box());
          expect(await box()).toHaveProperty("checked", !setting);
          expect(await sent()).toEqual([
            "start_print",
            "dragon.ctb",
            !setting,
            undefined,
          ]);
        },
      );

      it("is not carried over to the next file", async () => {
        const { rerender } = render(dialogFor(printable, vi.fn()));
        vi.spyOn(api, "fileDetails").mockResolvedValue({
          filename: "x.ctb",
          path: "x.ctb",
          bed_size_mm: [68, 120, 150],
          height_mm: 42.5,
          layer_count: 850,
          layer_height_mm: 0.05,
          resolution: [1440, 2560],
          print_time_secs: 7200,
          ...plain,
          adhesion_check: false,
          prints: null,
        });
        queryClient.clear();
        rerender(dialogFor({ ...printable, path: "a.ctb" }, vi.fn()));
        fireEvent.click(await box());
        expect(await box()).toBeChecked();
        rerender(dialogFor({ ...printable, path: "b.ctb" }, vi.fn()));
        await waitFor(async () => expect(await box()).not.toBeChecked());
      });

      it("is not offered where it cannot be done", async () => {
        renderPrintable();
        await screen.findByText("850");
        expect(screen.queryByRole("checkbox")).toBeNull();
      });
    });

    it("warns of a file for another printer, and still prints it", async () => {
      vi.spyOn(api, "printerCommand").mockResolvedValue();
      const onOpenChange = renderPrintable(vi.fn(), {
        misfit: {
          differs: "resolution",
          file: [4098, 2560],
          printer: [3840, 2400],
          sliced_for: "ELEGOO Mars 3",
        },
      });

      fireEvent.click(
        await screen.findByRole("button", { name: "Start print anyway" }),
      );

      const warning = screen.getByRole("status");
      expect(warning).toHaveTextContent("it was sliced for ELEGOO Mars 3");
      expect(warning).toHaveTextContent(
        "a screen of 4098 × 2560 pixels; this printer's has 3840 × 2400,",
      );
      await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
    });

    it("says when the vat holds less than the print takes", async () => {
      renderPrintable(vi.fn(), { vat_ml: 300 });

      await waitFor(() =>
        expect(screen.getByRole("status")).toHaveTextContent(
          "more resin than the vat holds (300 ml)",
        ),
      );
      // It is no reason to think twice about the file.
      expect(screen.getByRole("button", { name: "Start print" })).toBeVisible();
    });

    it("warns of a screen of another size", async () => {
      renderPrintable(vi.fn(), {
        misfit: {
          differs: "size",
          file: [68.04, 120.96],
          printer: [74, 131],
          sliced_for: null,
        },
      });

      expect(
        await screen.findByText("This file seems to be for another printer"),
      ).toBeInTheDocument();
      expect(screen.getByRole("status")).toHaveTextContent(
        "a screen of 68.0 × 121.0 mm; this printer's measures 74.0 × 131.0 mm,",
      );
    });

    it("says why the print was not started, and stays open", async () => {
      vi.spyOn(api, "printerCommand").mockRejectedValue(
        new ApiError(409, "A print is already under way.", "print_in_progress"),
      );
      const onOpenChange = renderPrintable();

      fireEvent.click(screen.getByRole("button", { name: "Start print" }));

      await waitFor(() =>
        expect(toast.error).toHaveBeenCalledWith(
          "A print is already under way.",
        ),
      );
      expect(onOpenChange).not.toHaveBeenCalled();
      expect(toast.success).not.toHaveBeenCalled();
      await waitFor(() =>
        expect(
          screen.getByRole("button", { name: "Start print" }),
        ).not.toHaveAttribute("aria-disabled", "true"),
      );
    });

    it("starts one print however often the button is pressed", async () => {
      let done: () => void = () => {};
      vi.spyOn(api, "printerCommand").mockReturnValue(
        new Promise<void>((resolve) => (done = resolve)),
      );
      renderPrintable();

      fireEvent.click(screen.getByRole("button", { name: "Start print" }));
      const waiting = await screen.findByRole("button", { name: "Starting…" });
      expect(waiting).toHaveAttribute("aria-disabled", "true");
      // Nor can the file be deleted while its print is being started.
      expect(screen.getByRole("button", { name: "Delete" })).toHaveAttribute(
        "aria-disabled",
        "true",
      );
      fireEvent.click(waiting);

      expect(api.printerCommand).toHaveBeenCalledTimes(1);
      done();
    });

    it("says what its figures are", async () => {
      renderPrintable();
      expect(await screen.findByText("Layers")).toBeInTheDocument();
      expect(screen.getByText("850")).toBeInTheDocument();
      expect(screen.getByText("Print time")).toBeInTheDocument();
      expect(screen.getByText("42.5 mm")).toBeInTheDocument();
      expect(
        screen.getByRole("img", { name: "Preview of the print" }),
      ).toBeInTheDocument();
    });
  });

  describe("when the file is no longer there", () => {
    const gone = new ApiError(
      404,
      "This file is no longer there.",
      "file_gone",
    );

    it("says so, closes and has the list fetched again", async () => {
      vi.spyOn(api, "deleteFile").mockRejectedValue(gone);
      const invalidate = vi.spyOn(queryClient, "invalidateQueries");
      const onOpenChange = renderDialog();

      await deleteConfirmed();

      await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
      expect(toast.error).toHaveBeenCalledWith("This file is no longer there.");
      expect(invalidate).toHaveBeenCalledWith({ queryKey: ["files"] });
    });

    it("does the same when a print of it is asked for", async () => {
      vi.spyOn(api, "fileDetails").mockRejectedValue(gone);
      vi.spyOn(api, "printerCommand").mockRejectedValue(gone);
      const invalidate = vi.spyOn(queryClient, "invalidateQueries");
      const onOpenChange = vi.fn();
      render(dialogFor(printable, onOpenChange));

      fireEvent.click(screen.getByRole("button", { name: "Start print" }));

      await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
      expect(toast.error).toHaveBeenCalledWith("This file is no longer there.");
      expect(invalidate).toHaveBeenCalledWith({ queryKey: ["files"] });
    });
  });

  describe("when the entry is a folder now", () => {
    it("closes and has the list fetched again when a print is asked for", async () => {
      const folder = new ApiError(
        400,
        "A folder has this name, not a file.",
        "name_is_a_folder",
      );
      vi.spyOn(api, "fileDetails").mockRejectedValue(folder);
      vi.spyOn(api, "printerCommand").mockRejectedValue(folder);
      const invalidate = vi.spyOn(queryClient, "invalidateQueries");
      const onOpenChange = vi.fn();
      render(dialogFor(printable, onOpenChange));

      fireEvent.click(screen.getByRole("button", { name: "Start print" }));

      await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
      expect(toast.error).toHaveBeenCalledWith(
        "A folder has this name, not a file.",
      );
      expect(invalidate).toHaveBeenCalledWith({ queryKey: ["files"] });
    });
  });

  it("goes to the dashboard once a print is started", async () => {
    vi.spyOn(api, "fileDetails").mockReturnValue(new Promise(() => {}));
    vi.spyOn(api, "printerCommand").mockResolvedValue();
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/files"]}>
          <FileDetailDialog
            file={printable}
            open={true}
            onOpenChange={vi.fn()}
          />
          <Routes>
            <Route path="/" element={<p>the dashboard</p>} />
            <Route path="/files" element={<p>the files</p>} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(screen.getByText("the files")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Start print" }));

    expect(await screen.findByText("the dashboard")).toBeInTheDocument();
  });

  it("deletes once when the confirmation is pressed twice in one go", async () => {
    const remove = vi
      .spyOn(api, "deleteFile")
      .mockReturnValue(new Promise(() => {}));
    renderDialog();
    fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    const confirm = await screen.findByRole("button", {
      name: "Delete the file",
    });

    act(() => {
      confirm.click();
      confirm.click();
    });

    expect(remove).toHaveBeenCalledTimes(1);
  });
});

// From upstream, in this page's words.
describe("FileDetailDialog preview", () => {
  const model = { filename: "xyz.ctb", path: "xyz.ctb", can_be_printed: true };

  function detailsWith(layer_count: number) {
    return {
      filename: "xyz.ctb",
      path: "xyz.ctb",
      bed_size_mm: [143.43, 89.6, 175] as [number, number, number],
      height_mm: 5.5,
      layer_count,
      layer_height_mm: 0.05,
      resolution: [4098, 2560] as [number, number],
      print_time_secs: 872,
      ...plain,
    };
  }

  function renderPreview() {
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const dialog = (open: boolean) => (
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <FileDetailDialog file={model} open={open} onOpenChange={() => {}} />
        </MemoryRouter>
      </QueryClientProvider>
    );
    const { rerender } = render(dialog(true));
    return { setOpen: (open: boolean) => rerender(dialog(open)) };
  }

  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("loads a new picture when the file was replaced under the same name", async () => {
    const now = vi.spyOn(Date, "now").mockReturnValue(1000);
    const fileDetails = vi
      .spyOn(api, "fileDetails")
      .mockResolvedValue(detailsWith(110));
    const { setOpen } = renderPreview();
    await screen.findByText("110");
    const oldUrl = screen
      .getByAltText("Preview of the print")
      .getAttribute("src");

    setOpen(false);
    now.mockReturnValue(2000);
    fileDetails.mockResolvedValue(detailsWith(220));
    setOpen(true);

    await screen.findByText("220");
    expect(screen.getByAltText("Preview of the print")).not.toHaveAttribute(
      "src",
      oldUrl,
    );
  });

  it("hides a preview that fails to load", async () => {
    vi.spyOn(api, "fileDetails").mockResolvedValue(detailsWith(110));
    renderPreview();
    const image = await screen.findByAltText("Preview of the print");

    fireEvent.error(image);

    expect(image).not.toBeVisible();
  });

  it("asks for no preview when the file cannot be read", async () => {
    const fileDetails = vi
      .spyOn(api, "fileDetails")
      .mockRejectedValue(new Error("API error: 500"));
    renderPreview();

    await waitFor(() => expect(fileDetails).toHaveBeenCalled());
    expect(
      screen.queryByAltText("Preview of the print"),
    ).not.toBeInTheDocument();
  });
});
