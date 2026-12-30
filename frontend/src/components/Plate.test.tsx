import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import Index from "@/pages/Index";
import { AccessContext, type AccessState } from "@/lib/access";
import { api, ApiError, type PlateLook } from "@/lib/api";
import { LanguageProvider } from "@/lib/i18n";

const STILL: PlateLook = {
  possible: true,
  can_heat: false,
  moving: null,
  ended: null,
};
const STIRS: PlateLook = {
  ...STILL,
  moving: {
    id: "one",
    what: "stir",
    ends_at: 1_800_000_000,
    heated: null,
    per_second: 9.8,
    stops: false,
  },
};

function renderHome(access: Partial<AccessState> = {}) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <LanguageProvider>
          <AccessContext.Provider value={access as AccessState}>
            <main id="content" tabIndex={-1} data-testid="content">
              <Index />
            </main>
          </AccessContext.Provider>
        </LanguageProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return client;
}

const press = (name: string) =>
  fireEvent.click(screen.getByRole("button", { name }));

describe("The plate", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
    vi.spyOn(api, "printStatus").mockResolvedValue({
      state: "IDLE",
      progress: 0,
      selected_file: "",
    });
    vi.spyOn(api, "waiting").mockResolvedValue({ waiting: null, ended: null });
    vi.spyOn(api, "receivedFile").mockResolvedValue({ file: null });
    vi.spyOn(api, "lastPrint").mockResolvedValue(null);
  });

  it("stirs once the question is answered, for as long as asked", async () => {
    vi.spyOn(api, "plate").mockResolvedValue(STILL);
    const move = vi.spyOn(api, "movePlate").mockResolvedValue(STIRS);
    renderHome();
    fireEvent.click(
      await screen.findByRole("button", { name: "Stir the resin" }),
    );
    expect(screen.getByRole("dialog")).toHaveTextContent("Is the plate empty");
    expect(screen.getByRole("button", { name: "Not yet" })).toHaveFocus();
    expect(move).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("For"), { target: { value: "5" } });
    press("Yes, stir");
    expect(
      await screen.findByText("The resin is being stirred"),
    ).toBeInTheDocument();
    expect(move).toHaveBeenCalledWith("stir", 5, true, false, false);
    // No print is offered meanwhile.
    expect(screen.queryByText("Ready to print")).toBeNull();
    expect(screen.queryByRole("button", { name: "Stir the resin" })).toBeNull();
  });

  it("goes down to the film once somebody saw that nothing is there", async () => {
    vi.spyOn(api, "plate").mockResolvedValue({ ...STILL, stirs_down_to: 0.5 });
    const move = vi.spyOn(api, "movePlate").mockResolvedValue(STIRS);
    renderHome();
    fireEvent.click(
      await screen.findByRole("button", { name: "Stir the resin" }),
    );
    const near = screen.getByRole("radio", { name: /Without touching/ });
    const film = screen.getByRole("radio", { name: /at your own risk/ });
    expect(near).toBeChecked();
    expect(screen.queryByText(/break the screen/)).toBeNull();
    fireEvent.click(film);
    expect(screen.getByText(/break the screen/)).toBeVisible();
    press("Yes, stir");
    expect(move).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("checkbox", { name: /I filtered/ }));
    // Chosen anew, it is to be looked at anew.
    fireEvent.click(near);
    fireEvent.click(film);
    expect(
      screen.getByRole("checkbox", { name: /I filtered/ }),
    ).not.toBeChecked();
    fireEvent.click(screen.getByRole("checkbox", { name: /I filtered/ }));
    press("Yes, stir");
    await waitFor(() =>
      expect(move).toHaveBeenCalledWith("stir", 5, true, false, true),
    );
  });

  it("offers no film to a print that drips", async () => {
    vi.spyOn(api, "plate").mockResolvedValue({ ...STILL, stirs_down_to: 0.5 });
    vi.spyOn(api, "lastPrint").mockResolvedValue({
      filename: "dragon.ctb",
      end_time: Math.floor(Date.now() / 1000) - 60,
      outcome: "completed",
    } as Awaited<ReturnType<typeof api.lastPrint>>);
    renderHome();
    fireEvent.click(
      await screen.findByRole("button", { name: "Have it drip" }),
    );
    expect(screen.getByRole("dialog")).toBeVisible();
    expect(screen.queryByRole("radio")).toBeNull();
  });

  it.each([
    ["an older server", undefined, /3 mm above the film/],
    ["a plate kept higher up", 1, /then nears the film/],
    ["a plate kept where it vibrates", 3, /3 mm above the film/],
  ])("offers no film with %s", async (_, stirs_down_to, said) => {
    vi.spyOn(api, "plate").mockResolvedValue({ ...STILL, stirs_down_to });
    renderHome();
    fireEvent.click(
      await screen.findByRole("button", { name: "Stir the resin" }),
    );
    expect(screen.getByRole("dialog")).toHaveTextContent(said);
    expect(screen.queryByRole("radio")).toBeNull();
  });

  it("says what is printed after that", async () => {
    vi.spyOn(api, "plate").mockResolvedValue({
      ...STIRS,
      moving: { ...STIRS.moving!, then: "a.ctb" },
    });
    renderHome();
    expect(
      await screen.findByText(
        "a.ctb is printed after that. If you stop the plate, it is not.",
      ),
    ).toBeVisible();
  });

  it("says how quickly it vibrates, but not aloud", async () => {
    vi.spyOn(api, "plate").mockResolvedValue(STIRS);
    renderHome();
    const said = await screen.findByText("About 10 vibrations a second.");
    expect(said.closest("[role=status]")).toBeNull();
    // What comes and goes does not move the button that stops the plate.
    const button = screen.getByRole("button", { name: "Stop the plate" });
    expect(
      button.compareDocumentPosition(said) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("keeps the line of the vibrations while it rests", async () => {
    // Or the switches below would move from under a finger.
    vi.spyOn(api, "plate").mockResolvedValue({
      ...STIRS,
      moving: { ...STIRS.moving!, per_second: null },
    });
    renderHome();
    expect(await screen.findByTestId("plate-rate")).toBeEmptyDOMElement();
  });

  it("says nothing of a heater that it was told nothing of", async () => {
    const { heated, ...older } = STIRS.moving!;
    expect(heated).toBeNull();
    vi.spyOn(api, "plate").mockResolvedValue({
      ...STIRS,
      moving: older as PlateLook["moving"],
    });
    renderHome();
    await screen.findByText("The resin is being stirred");
    expect(screen.queryByText(/heater/)).toBeNull();
  });

  it("counts one vibration as one", async () => {
    vi.spyOn(api, "plate").mockResolvedValue({
      ...STIRS,
      moving: { ...STIRS.moving!, per_second: 1.2 },
    });
    renderHome();
    await screen.findByText("About 1 vibration a second.");
  });

  it.each([{ per_second: null }, { stops: true }])(
    "says no such thing with %o",
    async (now) => {
      vi.spyOn(api, "plate").mockResolvedValue({
        ...STIRS,
        moving: { ...STIRS.moving!, ...now },
      });
      renderHome();
      await screen.findByText("The resin is being stirred");
      expect(screen.queryByText(/vibrations? a second/)).toBeNull();
    },
  );

  it("is not shown as it was before it was asked to move", async () => {
    let before: (look: PlateLook) => void = () => {};
    vi.spyOn(api, "plate")
      .mockResolvedValueOnce(STILL)
      .mockReturnValueOnce(
        new Promise((resolve) => {
          before = resolve;
        }),
      )
      .mockResolvedValue(STIRS);
    vi.spyOn(api, "movePlate").mockResolvedValue(STIRS);
    const client = renderHome();
    fireEvent.click(
      await screen.findByRole("button", { name: "Stir the resin" }),
    );
    void client.invalidateQueries({ queryKey: ["plate"] });
    press("Yes, stir");
    await screen.findByRole("button", { name: "Stop the plate" });
    before(STILL);
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(
      screen.getByRole("button", { name: "Stop the plate" }),
    ).toBeInTheDocument();
  });

  it("no longer warns who asked for that, but still asks", async () => {
    vi.spyOn(api, "plate").mockResolvedValue(STILL);
    vi.spyOn(api, "movePlate").mockResolvedValue(STILL);
    renderHome();
    fireEvent.click(
      await screen.findByRole("button", { name: "Stir the resin" }),
    );
    expect(screen.getByRole("dialog")).toHaveTextContent("Stay beside");
    fireEvent.click(screen.getByLabelText("Do not tell me this again"));
    press("Yes, stir");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    press("Stir the resin");
    const again = screen.getByRole("dialog");
    expect(again).not.toHaveTextContent("Stay beside");
    expect(again).toHaveTextContent("Is the plate empty");
  });

  it("goes on warning who closed the window", async () => {
    vi.spyOn(api, "plate").mockResolvedValue(STILL);
    renderHome();
    fireEvent.click(
      await screen.findByRole("button", { name: "Stir the resin" }),
    );
    fireEvent.click(screen.getByLabelText("Do not tell me this again"));
    press("Not yet");
    press("Stir the resin");
    expect(screen.getByRole("dialog")).toHaveTextContent("Stay beside");
  });

  it("says in the window why it does not move", async () => {
    vi.spyOn(api, "plate").mockResolvedValue(STILL);
    vi.spyOn(api, "movePlate").mockRejectedValue(
      new ApiError(409, "The plate is already moving.", "plate_moving"),
    );
    renderHome();
    fireEvent.click(
      await screen.findByRole("button", { name: "Stir the resin" }),
    );
    press("Yes, stir");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The plate is already moving.",
    );
  });

  it("is stopped by a press, and says that it stops", async () => {
    vi.spyOn(api, "plate").mockResolvedValue(STIRS);
    const stop = vi.spyOn(api, "stopPlate").mockResolvedValue({
      ...STIRS,
      moving: { ...STIRS.moving!, stops: true },
    });
    renderHome();
    fireEvent.click(
      await screen.findByRole("button", { name: "Stop the plate" }),
    );
    expect(
      await screen.findByText("The plate goes back up, then stops."),
    ).toBeInTheDocument();
    expect(stop).toHaveBeenCalledWith("one");
    // The button is gone, and with it what had focus.
    await waitFor(() => expect(screen.getByTestId("content")).toHaveFocus());
  });

  it("says no end while the bottom is looked for", async () => {
    vi.spyOn(api, "plate").mockResolvedValue({
      ...STIRS,
      moving: { ...STIRS.moving!, ends_at: null },
    });
    renderHome();
    expect(
      await screen.findByText(/The plate first looks for the bottom/),
    ).toBeInTheDocument();
    expect(screen.queryByText(/^Until /)).toBeNull();
  });

  it.each(["CLOSED", "PRINTING"])(
    "can be stopped, whatever the printer says meanwhile: %s",
    async (state) => {
      vi.spyOn(api, "printStatus").mockResolvedValue({
        state,
        progress: 0,
        selected_file: "",
      } as Awaited<ReturnType<typeof api.printStatus>>);
      vi.spyOn(api, "plate").mockResolvedValue(STIRS);
      renderHome();
      expect(
        await screen.findByRole("button", { name: "Stop the plate" }),
      ).toBeInTheDocument();
      expect(screen.queryByText("Printer not answering")).toBeNull();
    },
  );

  it("does not close, as if called off, while it is asked", async () => {
    vi.spyOn(api, "plate").mockResolvedValue(STILL);
    let answer: (failure: unknown) => void = () => {};
    vi.spyOn(api, "movePlate").mockReturnValue(
      new Promise((_, reject) => {
        answer = reject;
      }),
    );
    renderHome();
    fireEvent.click(
      await screen.findByRole("button", { name: "Stir the resin" }),
    );
    press("Yes, stir");
    press("Not yet");
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    answer(new ApiError(409, "At rest it is not.", "plate_not_ready"));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "At rest it is not.",
    );
    press("Not yet");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("says why it stopped before its time, until that is read", async () => {
    vi.spyOn(api, "plate").mockResolvedValue({
      ...STILL,
      ended: { id: "one", what: "drip", why: "too_low" },
    });
    const read = vi.spyOn(api, "stopPlate").mockResolvedValue(STILL);
    renderHome();
    expect(
      await screen.findByText(/^The plate is too close to the vat/),
    ).toBeInTheDocument();
    press("Understood");
    await waitFor(() =>
      expect(screen.queryByText(/^The plate is too close/)).toBeNull(),
    );
    expect(read).toHaveBeenCalledWith("one");
  });

  it("vibrates after a print, without saying that the plate is empty", async () => {
    vi.spyOn(api, "plate").mockResolvedValue(STILL);
    vi.spyOn(api, "lastPrint").mockResolvedValue({
      filename: "dragon.ctb",
      end_time: Math.floor(Date.now() / 1000) - 60,
      outcome: "completed",
    } as Awaited<ReturnType<typeof api.lastPrint>>);
    const move = vi.spyOn(api, "movePlate").mockResolvedValue(STILL);
    renderHome();
    fireEvent.click(
      await screen.findByRole("button", { name: "Have it drip" }),
    );
    press("Yes, vibrate");
    await waitFor(() =>
      expect(move).toHaveBeenCalledWith("drip", 10, false, false, false),
    );
  });

  it("heats while a print drips, unless that is unticked", async () => {
    vi.spyOn(api, "plate").mockResolvedValue({ ...STILL, can_heat: true });
    vi.spyOn(api, "lastPrint").mockResolvedValue({
      filename: "dragon.ctb",
      end_time: Math.floor(Date.now() / 1000) - 60,
      outcome: "completed",
    } as Awaited<ReturnType<typeof api.lastPrint>>);
    const move = vi
      .spyOn(api, "movePlate")
      .mockResolvedValue({ ...STILL, can_heat: true });
    renderHome();
    // Not for the resin to be stirred.
    fireEvent.click(
      await screen.findByRole("button", { name: "Stir the resin" }),
    );
    expect(screen.queryByLabelText(/^Heat meanwhile/)).toBeNull();
    press("Not yet");
    for (const heat of [true, false, false]) {
      fireEvent.click(screen.getByRole("button", { name: "Have it drip" }));
      const box = screen.getByLabelText<HTMLInputElement>(/^Heat meanwhile/);
      // As it was left the last time.
      if (box.checked !== heat) fireEvent.click(box);
      press("Yes, vibrate");
      await waitFor(() =>
        expect(move).toHaveBeenLastCalledWith("drip", 10, false, heat, false),
      );
      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    }
    fireEvent.click(screen.getByRole("button", { name: "Have it drip" }));
    expect(screen.getByLabelText(/^Heat meanwhile/)).not.toBeChecked();
  });

  it.each([
    [true, "The heater is on meanwhile."],
    [false, /^The heater could not be switched on/],
  ])("says whether the heater came on: %s", async (heated, said) => {
    vi.spyOn(api, "plate").mockResolvedValue({
      ...STILL,
      moving: { ...STIRS.moving!, what: "drip", heated },
    });
    renderHome();
    const told = await screen.findByText(said);
    expect(told.closest("[role=status]")).not.toBeNull();
    const button = screen.getByRole("button", { name: "Stop the plate" });
    expect(
      button.compareDocumentPosition(told) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it.each<[string, PlateLook, Partial<AccessState>]>([
    [
      "on a printer reached over the network",
      { ...STILL, possible: false },
      {},
    ],
    ["from the Internet", STILL, { fromInternet: true }],
  ])("is not offered %s", async (_, look, access) => {
    const asked = vi.spyOn(api, "plate").mockResolvedValue(look);
    renderHome(access);
    expect(await screen.findByText("Ready to print")).toBeInTheDocument();
    if (look.possible) expect(asked).not.toHaveBeenCalled();
    else await waitFor(() => expect(asked).toHaveBeenCalled());
    expect(screen.queryByRole("button", { name: "Stir the resin" })).toBeNull();
  });
});
