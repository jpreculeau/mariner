import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Equipment } from "./Equipment";
import {
  api,
  ApiError,
  type EquipmentAnswer,
  type EquipmentNow,
  type EquipmentOne,
} from "@/lib/api";
import { I18nContext, formatClock, i18nFor } from "@/lib/i18n";

const heater = (more: Partial<EquipmentOne> = {}): EquipmentOne => ({
  id: "heater",
  state: "off",
  until: null,
  off_at: null,
  ...more,
});
const fan = (more: Partial<EquipmentOne> = {}): EquipmentOne => ({
  ...heater(more),
  id: "fan",
});
const now = (
  equipment: EquipmentOne[],
  more: Partial<EquipmentNow> = {},
): EquipmentNow => ({ equipment, temperature: null, problem: null, ...more });
const done = (said: EquipmentNow): EquipmentAnswer => ({
  confirm: null,
  problem: null,
  now: said,
});

function draw(said: EquipmentNow, lang?: "fr", folded = false) {
  vi.spyOn(api, "equipment").mockResolvedValue(said);
  const part = <Equipment folded={folded} />;
  return render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      {lang ? (
        <I18nContext.Provider value={i18nFor(lang, vi.fn())}>
          {part}
        </I18nContext.Provider>
      ) : (
        part
      )}
    </QueryClientProvider>,
  );
}

const theSwitch = (name: string) => screen.findByRole("switch", { name });

describe("Equipment", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("is in a line while something else matters more, which opens", async () => {
    draw(
      now([heater({ state: "on" }), fan()], {
        temperature: { degrees: 25.2, unit: "°C" },
      }),
      undefined,
      true,
    );
    const line = await screen.findByRole("button", { name: /Equipment/ });
    expect(line).toHaveTextContent("25.2 °C · Heater: On · Fan: Off");
    expect(line).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("switch")).toBeNull();
    fireEvent.click(line);
    expect(line).toHaveAttribute("aria-expanded", "true");
    expect(screen.getAllByRole("switch")).toHaveLength(2);
  });

  it("is not there where nothing is set up", async () => {
    const { container } = draw(now([]));
    await waitFor(() => expect(api.equipment).toHaveBeenCalled());
    await act(async () => {});
    expect(container).toBeEmptyDOMElement();
  });

  it("shows how each one is, how warm it is and when it goes off", async () => {
    draw(
      now([heater({ state: "on", off_at: 1767270000 }), fan()], {
        temperature: { degrees: 21.4, unit: "°C" },
      }),
    );
    expect(await theSwitch("Heater")).toBeChecked();
    expect(await theSwitch("Heater")).toHaveAccessibleDescription(
      `On · 21.4\u00a0°C · goes off around ${formatClock("en", 1767270000)}`,
    );
    expect(await theSwitch("Fan")).not.toBeChecked();
    expect(await theSwitch("Fan")).toHaveAccessibleDescription("Off");
  });

  it("says what each one stays on for", async () => {
    draw(
      now([
        heater({ state: "on", until: "print" }),
        fan({ state: "on", until: "printer" }),
      ]),
      "fr",
    );
    expect(await theSwitch("Chauffage")).toHaveAccessibleDescription(
      "En marche · jusqu'à la fin de l'impression",
    );
    expect(await theSwitch("Ventilation")).toHaveAccessibleDescription(
      "En marche · tant que l'imprimante est allumée",
    );
  });

  it("has a switch for the light, that says no more than on or off", async () => {
    const light = (state: "on" | "off"): EquipmentOne => ({
      ...heater({ state }),
      id: "light",
    });
    draw(now([light("on")]), "fr");
    expect(await theSwitch("Lumière")).toHaveAccessibleDescription("En marche");
    const send = vi
      .spyOn(api, "switchEquipment")
      .mockResolvedValue(done(now([light("off")])));
    fireEvent.click(await theSwitch("Lumière"));
    await waitFor(async () =>
      expect(await theSwitch("Lumière")).not.toBeChecked(),
    );
    expect(send).toHaveBeenCalledWith("light", false, false);
  });

  it("does not hide that nothing will switch the heater off", async () => {
    draw(now([heater({ state: "on" })]));
    expect(await theSwitch("Heater")).toHaveAccessibleDescription(
      "On · nothing is set to switch it off",
    );
  });

  it("switches, and shows what is said and not what was asked", async () => {
    draw(now([heater(), fan()]));
    const send = vi
      .spyOn(api, "switchEquipment")
      .mockResolvedValue(done(now([heater(), fan()])));
    fireEvent.click(await theSwitch("Heater"));
    expect(
      await screen.findByText("Asked. Waiting for the plug to say so."),
    ).toBeInTheDocument();
    expect(send).toHaveBeenCalledWith("heater", true, false);
    expect(await theSwitch("Heater")).not.toBeChecked();
  });

  it("shows the change at once when it is said at once", async () => {
    draw(now([heater({ state: "on" })]));
    vi.spyOn(api, "switchEquipment").mockResolvedValue(done(now([heater()])));
    fireEvent.click(await theSwitch("Heater"));
    await waitFor(() => expect(screen.getByRole("switch")).not.toBeChecked());
    expect(api.switchEquipment).toHaveBeenCalledWith("heater", false, false);
    expect(screen.queryByText(/Waiting for the plug/)).toBeNull();
  });

  it("says when the plug never says that it did", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    draw(now([heater()]));
    vi.spyOn(api, "switchEquipment").mockResolvedValue(done(now([heater()])));
    fireEvent.click(await theSwitch("Heater"));
    await screen.findByText(/Waiting for the plug/);
    const asked = vi.mocked(api.equipment).mock.calls.length;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(21_000);
    });
    expect(screen.getByRole("alert")).toHaveTextContent("Go and see it.");
    // Asked more often meanwhile.
    expect(vi.mocked(api.equipment).mock.calls.length - asked).toBeGreaterThan(
      5,
    );
    // Late, but it did: there is nothing to go and see any more.
    vi.mocked(api.equipment).mockResolvedValue(now([heater({ state: "on" })]));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(11_000);
    });
    expect(screen.getByRole("switch")).toBeChecked();
    // An edge, where the colour alone is too close to that of the page.
    expect(screen.getByRole("switch").firstElementChild).toHaveClass(
      "border-signal-ink",
    );
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("asks first where the server wants it confirmed", async () => {
    draw(now([heater({ state: "on" }), fan({ state: "on" })]));
    const send = vi
      .spyOn(api, "switchEquipment")
      .mockResolvedValueOnce({ confirm: "printing", problem: null, now: null })
      .mockResolvedValueOnce(done(now([heater({ state: "on" }), fan()])));
    fireEvent.click(await theSwitch("Fan"));
    const dialog = await screen.findByRole("dialog", {
      name: "Switch the fan off?",
    });
    expect(dialog).toHaveTextContent("A print is under way");
    fireEvent.click(screen.getByRole("button", { name: "Switch off" }));
    await waitFor(() =>
      expect(send).toHaveBeenLastCalledWith("fan", false, true),
    );
    await waitFor(async () => expect(await theSwitch("Fan")).not.toBeChecked());
  });

  it("does nothing when it is left as it is", async () => {
    draw(now([heater()]));
    const send = vi
      .spyOn(api, "switchEquipment")
      .mockResolvedValue({ confirm: "away", problem: null, now: null });
    fireEvent.click(await theSwitch("Heater"));
    await screen.findByRole("dialog", { name: "Switch the heater on?" });
    fireEvent.click(screen.getByRole("button", { name: "Leave it" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(send).toHaveBeenCalledTimes(1);
  });

  it("says why it was not done", async () => {
    draw(now([heater()]));
    vi.spyOn(api, "switchEquipment").mockResolvedValue({
      confirm: null,
      problem: "no_timer",
      now: now([heater()]),
    });
    fireEvent.click(await theSwitch("Heater"));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "This could not be done. A timer did not start.",
    );
  });

  it("says that a fan with no timer is on all the same", async () => {
    draw(now([fan()]));
    vi.spyOn(api, "switchEquipment").mockResolvedValue({
      confirm: null,
      problem: "no_timer",
      now: now([fan({ state: "on" })]),
    });
    fireEvent.click(await theSwitch("Fan"));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "nothing will switch it off by itself",
    );
    expect(await theSwitch("Fan")).toBeChecked();
    // And goes on saying it.
    await act(async () => {});
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });

  it("says when Meepearl itself refuses", async () => {
    draw(now([heater()]));
    vi.spyOn(api, "switchEquipment").mockRejectedValue(
      new ApiError(404, "This is not set up.", "equipment_not_set_up"),
    );
    fireEvent.click(await theSwitch("Heater"));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "This is not set up.",
    );
    // One way to what to do about it: that of the failure.
    expect(
      screen
        .getAllByRole("link", { name: "What to do?" })
        .map((link) => link.getAttribute("href")),
    ).toEqual(["?help=errors.error-equipment_not_set_up"]);
  });

  it("offers both where nothing is known, and says why", async () => {
    draw(now([heater({ state: null })], { problem: "unreachable" }));
    const send = vi
      .spyOn(api, "switchEquipment")
      .mockResolvedValue(done(now([heater()])));
    const off = await screen.findByRole("button", {
      name: "Switch off (Heater)",
    });
    expect(screen.queryByRole("switch")).toBeNull();
    expect(screen.getByText(/Home Assistant cannot be reached/)).toBeVisible();
    fireEvent.click(off);
    await waitFor(() =>
      expect(send).toHaveBeenCalledWith("heater", false, false),
    );
  });

  it("takes back what it said was not done once it is", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    draw(now([heater({ state: "on" })]));
    vi.spyOn(api, "switchEquipment").mockResolvedValue({
      confirm: null,
      problem: "unreachable",
      now: now([heater({ state: "on" })]),
    });
    fireEvent.click(await theSwitch("Heater"));
    await screen.findByRole("alert");
    // Meepearl asked again, and it went off.
    vi.mocked(api.equipment).mockResolvedValue(now([heater()]));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(11_000);
    });
    expect(screen.getByRole("switch")).not.toBeChecked();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it.each([heater, fan])("says no more of it once it is on", async (one) => {
    const { id } = one();
    draw(now([one()]));
    vi.spyOn(api, "switchEquipment").mockResolvedValue({
      confirm: null,
      problem: "no_answer",
      now: now([one({ state: "on" })]),
    });
    fireEvent.click(await theSwitch(id === "heater" ? "Heater" : "Fan"));
    await waitFor(() => expect(screen.getByRole("switch")).toBeChecked());
    await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
  });

  it("takes back that Meepearl was not reached once the plug did it", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    draw(now([heater()]));
    vi.spyOn(api, "switchEquipment").mockRejectedValue(
      new ApiError(500, "It broke."),
    );
    fireEvent.click(await theSwitch("Heater"));
    await screen.findByRole("alert");
    vi.mocked(api.equipment).mockResolvedValue(now([heater({ state: "on" })]));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(11_000);
    });
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("leaves focus on the one that has it, not on the one last pressed", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    draw(now([heater(), fan()]));
    vi.spyOn(api, "switchEquipment").mockResolvedValue(
      done(now([heater(), fan({ state: "on" })])),
    );
    const other = await theSwitch("Fan");
    act(() => other.focus());
    fireEvent.click(other);
    const mine = await theSwitch("Heater");
    act(() => mine.focus());
    vi.mocked(api.equipment).mockResolvedValue(
      now([heater({ state: null }), fan({ state: "on" })]),
    );
    await act(async () => {
      await vi.advanceTimersByTimeAsync(11_000);
    });
    expect(
      screen.getByRole("button", { name: "Switch on (Heater)" }),
    ).toHaveFocus();
  });

  it("leaves focus on the one that was pressed when it is known again", async () => {
    draw(now([heater({ state: null }), fan({ state: null })]));
    vi.spyOn(api, "switchEquipment").mockResolvedValue(
      done(now([heater(), fan()])),
    );
    const off = await screen.findByRole("button", { name: "Switch off (Fan)" });
    act(() => off.focus());
    fireEvent.click(off);
    await waitFor(async () => expect(await theSwitch("Fan")).toHaveFocus());
  });

  it("sends one thing at a time", async () => {
    draw(now([heater(), fan()]));
    let answer = (_: EquipmentAnswer) => {};
    const send = vi.spyOn(api, "switchEquipment").mockReturnValue(
      new Promise((resolve) => {
        answer = resolve;
      }),
    );
    fireEvent.click(await theSwitch("Heater"));
    fireEvent.click(await theSwitch("Heater"));
    fireEvent.click(await theSwitch("Fan"));
    expect(send).toHaveBeenCalledTimes(1);
    await act(async () => answer(done(now([heater({ state: "on" }), fan()]))));
    expect(await theSwitch("Heater")).toBeChecked();
  });
});
