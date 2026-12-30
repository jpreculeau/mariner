import { describe, it, expect, vi, beforeEach } from "vitest";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { HomeAssistant } from "./HomeAssistant";
import { api, ApiError, type HomeAssistantLink } from "@/lib/api";
import { AccessContext, type AccessState } from "@/lib/access";
import { I18nContext, i18nFor } from "@/lib/i18n";

const none: HomeAssistantLink = {
  enabled: false,
  address: "",
  token_set: false,
  notify: "",
  script: "",
  sensor: "",
  heater: "",
  heater_timer: "",
  heat_on_file: false,
  heat_wait_minutes: 60,
  wait_warm: false,
  warm_from: 22,
  warm_to: 35,
  warm_minutes: 5,
  fan: "",
  fan_timer: "",
  fan_minutes: 30,
  light: "",
  light_follows: false,
  light_resin: false,
  prints_followed: true,
  last: null,
  built_in: [],
};
const linked: HomeAssistantLink = {
  ...none,
  enabled: true,
  address: "http://ha.local:8123",
  token_set: true,
  notify: "notify.phone",
};

function draw(link: HomeAssistantLink, fromInternet = false, lang?: "fr") {
  vi.spyOn(api, "homeAssistant").mockResolvedValue(link);
  const part = <HomeAssistant />;
  return render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <AccessContext.Provider value={{ fromInternet } as AccessState}>
        {lang ? (
          <I18nContext.Provider value={i18nFor(lang, vi.fn())}>
            {part}
          </I18nContext.Provider>
        ) : (
          part
        )}
      </AccessContext.Provider>
    </QueryClientProvider>,
  );
}

const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
const press = (name: string) =>
  fireEvent.click(screen.getByRole("button", { name }));

describe("HomeAssistant", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("is kept, switched on and tried with one button", async () => {
    const again = vi.spyOn(QueryClient.prototype, "invalidateQueries");
    draw(none);
    const save = vi.spyOn(api, "saveHomeAssistant").mockResolvedValue(linked);
    const tried = vi.spyOn(api, "tryHomeAssistant").mockResolvedValue({
      problem: null,
      temperature: null,
    });
    await screen.findByLabelText("Address of Home Assistant");
    expect(
      screen.queryByRole("button", { name: "Remove the link" }),
    ).toBeNull();
    expect(screen.getByLabelText("Long-lived access token")).toHaveAttribute(
      "type",
      "password",
    );
    type("Address of Home Assistant", "ha.local");
    type("Long-lived access token", "abc.def");
    type("Notification to use (optional)", "notify.phone");
    press("Save and try");

    expect(await screen.findByRole("status")).toHaveTextContent(
      "A trial message was handed to Home Assistant",
    );
    // What is followed of the upkeep depends on it.
    expect(again).toHaveBeenCalledWith({ queryKey: ["upkeep"] });
    expect(again).toHaveBeenCalledWith({ queryKey: ["robots", "settings"] });
    expect(save).toHaveBeenCalledWith({
      enabled: true,
      language: "en",
      address: "ha.local",
      token: "abc.def",
      notify: "notify.phone",
      script: "",
      sensor: "",
      heater: "",
      heater_timer: "",
      fan: "",
      fan_timer: "",
      light: "",
      heat_on_file: false,
      wait_warm: false,
      light_follows: false,
      light_resin: false,
    });
    expect(tried).toHaveBeenCalledTimes(1);
    // The token is no longer in the page, and the address is as it was kept.
    expect(screen.getByLabelText("Long-lived access token")).toHaveValue("");
    expect(screen.getByLabelText("Address of Home Assistant")).toHaveValue(
      "http://ha.local:8123",
    );
  });

  it("goes on with the token that is kept", async () => {
    draw(linked);
    const save = vi.spyOn(api, "saveHomeAssistant").mockResolvedValue(linked);
    vi.spyOn(api, "tryHomeAssistant").mockResolvedValue({
      problem: null,
      temperature: null,
    });
    await screen.findByText(/A token is kept, and is not shown/);
    press("Save and try");
    await screen.findByRole("status");
    expect(save.mock.calls[0][0]).not.toHaveProperty("token");
  });

  it("tells what the sensor says", async () => {
    draw(linked);
    const save = vi.spyOn(api, "saveHomeAssistant").mockResolvedValue(linked);
    vi.spyOn(api, "tryHomeAssistant").mockResolvedValue({
      problem: null,
      temperature: { degrees: 21.5, unit: "°C" },
    });
    await screen.findByLabelText("Address of Home Assistant");
    type("Temperature sensor (optional)", "sensor.shed");
    press("Save and try");
    expect(await screen.findByRole("status")).toHaveTextContent(
      "The sensor says 21.5 °C.",
    );
    expect(save.mock.calls[0][0]).toHaveProperty("sensor", "sensor.shed");
  });

  it("asks for a timer with a heater, and for nothing of it without one", async () => {
    draw(linked);
    const save = vi.spyOn(api, "saveHomeAssistant").mockResolvedValue(linked);
    vi.spyOn(api, "tryHomeAssistant").mockResolvedValue({
      problem: null,
      temperature: null,
    });
    await screen.findByLabelText("Address of Home Assistant");
    const box = "Switch the heater on when a file arrives";
    expect(screen.queryByLabelText("Timer that limits the heater")).toBeNull();
    expect(screen.queryByLabelText(box)).toBeNull();
    type("Heater to switch off after a print (optional)", "switch.heater");
    expect(screen.getByText(/not a safety device/)).toBeInTheDocument();
    press("Save and try");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "the heater needs a timer",
    );
    expect(save).not.toHaveBeenCalled();

    type("Timer that limits the heater", "timer.heater");
    press("Save and try");
    await screen.findByRole("status");
    expect(save.mock.calls[0][0]).toMatchObject({
      heater: "switch.heater",
      heater_timer: "timer.heater",
      heat_on_file: false,
      heat_wait_minutes: 60,
    });
  });

  it("switches the heater on for a file only when asked, for a while", async () => {
    const heated = {
      ...linked,
      heater: "switch.heater",
      heater_timer: "timer.heater",
    };
    draw(heated);
    const save = vi.spyOn(api, "saveHomeAssistant").mockResolvedValue(heated);
    vi.spyOn(api, "tryHomeAssistant").mockResolvedValue({
      problem: null,
      temperature: null,
    });
    const box = await screen.findByLabelText(
      "Switch the heater on when a file arrives",
    );
    expect(box).not.toBeChecked();
    const wait = "Switch it off if nothing is printed after (minutes)";
    fireEvent.click(box);
    expect(screen.getByLabelText(wait)).toHaveValue(60);
    for (const wrong of ["", "4", "241", "7.5"]) {
      type(wait, wrong);
      press("Save and try");
      expect(await screen.findByRole("alert")).toHaveTextContent(
        "from 5 to 240 minutes",
      );
    }
    expect(save).not.toHaveBeenCalled();
    type(wait, "30");
    press("Save and try");
    await screen.findByRole("status");
    expect(save.mock.calls[0][0]).toMatchObject({
      heat_on_file: true,
      heat_wait_minutes: 30,
    });
  });

  it("shows what is kept of the heater, and lets go of it with the heater", async () => {
    draw({
      ...linked,
      heater: "switch.heater",
      heater_timer: "timer.heater",
      heat_on_file: true,
      heat_wait_minutes: 45,
    });
    const save = vi.spyOn(api, "saveHomeAssistant").mockResolvedValue(linked);
    vi.spyOn(api, "tryHomeAssistant").mockResolvedValue({
      problem: null,
      temperature: null,
    });
    expect(
      await screen.findByLabelText("Switch the heater on when a file arrives"),
    ).toBeChecked();
    expect(
      screen.getByLabelText(
        "Switch it off if nothing is printed after (minutes)",
      ),
    ).toHaveValue(45);
    type("Heater to switch off after a print (optional)", "");
    press("Save and try");
    await screen.findByRole("status");
    expect(save.mock.calls[0][0]).toMatchObject({
      heater: "",
      heat_on_file: false,
    });
  });

  it("has prints wait for the right temperature only when asked", async () => {
    draw({ ...linked, sensor: "sensor.shed" });
    const save = vi.spyOn(api, "saveHomeAssistant").mockResolvedValue(linked);
    vi.spyOn(api, "tryHomeAssistant").mockResolvedValue({
      problem: null,
      temperature: null,
    });
    const box = await screen.findByRole("checkbox", {
      name: "Wait for the right temperature before printing",
    });
    expect(box).not.toBeChecked();
    expect(screen.queryByLabelText("From (°C)")).toBeNull();
    fireEvent.click(box);
    expect(screen.getByLabelText("From (°C)")).toHaveValue(22);
    for (const [label, wrong, right] of [
      ["From (°C)", "35", "20"],
      ["To (°C)", "51", "30"],
      ["Held for (minutes)", "31", "10"],
    ]) {
      type(label, wrong);
      press("Save and try");
      expect(await screen.findByRole("alert")).toHaveTextContent(
        "from 10 to 50 °C",
      );
      type(label, right);
    }
    expect(save).not.toHaveBeenCalled();
    press("Save and try");
    await waitFor(() => expect(save).toHaveBeenCalled());
    expect(save.mock.calls[0][0]).toMatchObject({
      wait_warm: true,
      warm_from: 20,
      warm_to: 30,
      warm_minutes: 10,
    });
  });

  it.each([
    ["with a heater that goes off before", true],
    ["without a heater", false],
  ])("minds how long the heater stays on: %s", async (_, heated) => {
    draw({
      ...linked,
      sensor: "sensor.shed",
      wait_warm: true,
      heater: heated ? "switch.heater" : "",
      heater_timer: heated ? "timer.heater" : "",
      heat_wait_minutes: 5,
    });
    const save = vi.spyOn(api, "saveHomeAssistant").mockResolvedValue(linked);
    vi.spyOn(api, "tryHomeAssistant").mockResolvedValue({
      problem: null,
      temperature: null,
    });
    await screen.findByLabelText("From (°C)");
    press("Save and try");
    await screen.findByRole(heated ? "alert" : "status");
    expect(save).toHaveBeenCalledTimes(heated ? 0 : 1);
    // With no sensor there is nothing to wait for.
    type("Temperature sensor (optional)", "");
    expect(screen.queryByLabelText("From (°C)")).toBeNull();
    press("Save and try");
    await waitFor(() =>
      expect(save.mock.lastCall?.[0]).toMatchObject({ wait_warm: false }),
    );
  });

  it("asks nothing about what the printer has of its own", async () => {
    draw({ ...linked, built_in: ["heater", "light"], light: "light.shed" });
    expect(await screen.findByText(/a heater of its own/)).toBeInTheDocument();
    expect(screen.queryByLabelText(/^Plug of the heater/)).toBeNull();
    expect(screen.queryByText(/a fan of its own/)).toBeNull();
    // Set up before: it is there to be removed.
    expect(screen.getByDisplayValue("light.shed")).toBeInTheDocument();
  });

  it("asks for a timer with a fan, and for how long it goes on", async () => {
    draw(linked);
    const save = vi.spyOn(api, "saveHomeAssistant").mockResolvedValue(linked);
    vi.spyOn(api, "tryHomeAssistant").mockResolvedValue({
      problem: null,
      temperature: null,
    });
    await screen.findByLabelText("Address of Home Assistant");
    const timer = "Timer that switches the fan off";
    const after = "Switch it off this long after the printer is off (minutes)";
    expect(screen.queryByLabelText(timer)).toBeNull();
    expect(screen.queryByLabelText(after)).toBeNull();
    type("Fan to keep on with the printer (optional)", "switch.air");
    expect(screen.getByLabelText(after)).toHaveValue(30);
    press("Save and try");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "the fan needs a timer",
    );
    type(timer, "timer.air");
    type(after, "300");
    press("Save and try");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "from 5 to 240 minutes",
    );
    expect(save).not.toHaveBeenCalled();
    type(after, "45");
    press("Save and try");
    await screen.findByRole("status");
    expect(save.mock.calls[0][0]).toMatchObject({
      fan: "switch.air",
      fan_timer: "timer.air",
      fan_minutes: 45,
    });
  });

  it("offers colours for a light, and not for a plug", async () => {
    draw(linked);
    const save = vi.spyOn(api, "saveHomeAssistant").mockResolvedValue(linked);
    vi.spyOn(api, "tryHomeAssistant").mockResolvedValue({
      problem: null,
      temperature: null,
    });
    const field = "Light by the printer (optional)";
    const colours = () => screen.queryByRole("checkbox", { name: /colour/ });
    await screen.findByLabelText(field);
    expect(colours()).toBeNull();
    type(field, "light.strip");
    expect(colours()).not.toBeChecked();
    fireEvent.click(colours()!);
    press("Save and try");
    await screen.findByRole("status");
    expect(save.mock.calls[0][0]).toMatchObject({
      light: "light.strip",
      light_follows: true,
      light_resin: false,
    });
    type(field, "switch.lamp");
    expect(colours()).toBeNull();
    press("Save and try");
    await waitFor(() => expect(save).toHaveBeenCalledTimes(2));
    expect(save.mock.calls[1][0]).toMatchObject({
      light: "switch.lamp",
      light_follows: false,
      light_resin: false,
    });
  });

  it("speaks of the colour of the resin once one was added", async () => {
    draw({ ...linked, light: "light.strip", light_follows: true });
    const resins = vi
      .spyOn(api, "resins")
      .mockResolvedValue({ resins: [], in_vat: null });
    await waitFor(() => expect(resins).toHaveBeenCalled());
    expect(screen.getAllByRole("checkbox")).toHaveLength(1);
    cleanup();

    resins.mockResolvedValue({
      resins: [{ name: "Aqua", colour: "#00c8c8" }],
      in_vat: "Aqua",
    });
    draw({ ...linked, light: "light.strip", light_follows: true });
    expect(
      await screen.findByRole("checkbox", { name: /colour of the resin/ }),
    ).not.toBeChecked();
  });

  it("shows what was ticked for the light", async () => {
    draw({
      ...linked,
      light: "light.strip",
      light_follows: true,
      light_resin: true,
    });
    const boxes = await screen.findAllByRole("checkbox");
    expect(boxes).toHaveLength(2);
    boxes.forEach((box) => expect(box).toBeChecked());
    // Of no use without the first.
    fireEvent.click(boxes[0]);
    expect(screen.getAllByRole("checkbox")).toHaveLength(1);
    const save = vi.spyOn(api, "saveHomeAssistant").mockResolvedValue(linked);
    vi.spyOn(api, "tryHomeAssistant").mockResolvedValue({
      problem: null,
      temperature: null,
    });
    fireEvent.click(screen.getByRole("button", { name: "Save and try" }));
    await waitFor(() =>
      expect(save.mock.calls[0][0]).toMatchObject({
        light_follows: false,
        light_resin: false,
      }),
    );
  });

  it("does not speak of a message where none is sent", async () => {
    draw({ ...linked, notify: "" });
    vi.spyOn(api, "saveHomeAssistant").mockResolvedValue({
      ...linked,
      notify: "",
    });
    vi.spyOn(api, "tryHomeAssistant").mockResolvedValue({
      problem: null,
      temperature: null,
    });
    await screen.findByLabelText("Address of Home Assistant");
    press("Save and try");
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Home Assistant answers.",
    );
  });

  it("says what is wrong, in the language of the page", async () => {
    draw(linked, false, "fr");
    const save = vi.spyOn(api, "saveHomeAssistant").mockResolvedValue(linked);
    vi.spyOn(api, "tryHomeAssistant").mockResolvedValue({
      problem: "token_refused",
      temperature: null,
    });
    await screen.findByLabelText("Adresse de Home Assistant");
    press("Enregistrer et essayer");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Home Assistant refuse ce jeton.",
    );
    expect(save.mock.calls[0][0]).toHaveProperty("language", "fr");
  });

  it("tries nothing that was not kept, and keeps what was typed", async () => {
    draw(linked);
    vi.spyOn(api, "saveHomeAssistant").mockRejectedValue(
      new ApiError(400, "Nothing was changed.", "home_assistant_not_valid"),
    );
    const tried = vi.spyOn(api, "tryHomeAssistant");
    await screen.findByLabelText("Address of Home Assistant");
    type("Notification to use (optional)", "Phone");
    press("Save and try");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Nothing was changed.",
    );
    expect(tried).not.toHaveBeenCalled();
    expect(screen.getByLabelText("Notification to use (optional)")).toHaveValue(
      "Phone",
    );
  });

  it("is removed whole, token included", async () => {
    draw(linked);
    const save = vi.spyOn(api, "saveHomeAssistant").mockResolvedValue(none);
    const tried = vi.spyOn(api, "tryHomeAssistant");
    await screen.findByLabelText("Address of Home Assistant");
    press("Remove the link");
    const asked = within(await screen.findByRole("dialog"));
    expect(
      asked.getByText("The address, the token and the names are erased.", {
        exact: false,
      }),
    ).toBeInTheDocument();
    expect(save).not.toHaveBeenCalled();
    fireEvent.click(asked.getByRole("button", { name: "Remove the link" }));
    expect(await screen.findByRole("status")).toHaveTextContent(
      "The link was removed.",
    );
    expect(save).toHaveBeenCalledWith({
      enabled: false,
      address: "",
      token: "",
      notify: "",
      script: "",
      sensor: "",
      heater: "",
      heater_timer: "",
      fan: "",
      fan_timer: "",
      light: "",
      heat_on_file: false,
      wait_warm: false,
      light_follows: false,
      light_resin: false,
    });
    expect(tried).not.toHaveBeenCalled();
    expect(screen.getByLabelText("Address of Home Assistant")).toHaveValue("");
    await waitFor(() =>
      expect(screen.getByLabelText("Address of Home Assistant")).toHaveFocus(),
    );
  });

  it("is left as it was when its removal is given up", async () => {
    draw(linked);
    const save = vi.spyOn(api, "saveHomeAssistant");
    await screen.findByLabelText("Address of Home Assistant");
    press("Remove the link");
    const cancel = await screen.findByRole("button", { name: "Cancel" });
    expect(cancel).toHaveFocus();
    fireEvent.click(cancel);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(save).not.toHaveBeenCalled();
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "Remove the link" }),
      ).toHaveFocus(),
    );
  });

  it("says what is not saved yet, until it is saved or put back", async () => {
    const kept = { ...linked, sensor: "sensor.shed" };
    draw(kept);
    const unsaved = () => screen.queryByText("Changes not saved");
    const box = await screen.findByRole("checkbox", {
      name: "Wait for the right temperature before printing",
    });
    expect(unsaved()).toBeNull();
    const scroll = vi.spyOn(box, "scrollIntoView");
    fireEvent.click(box);
    // The row that says it does not cover what was changed.
    await waitFor(() =>
      expect(scroll).toHaveBeenCalledWith({ block: "nearest" }),
    );
    expect(unsaved()).toBeInTheDocument();
    fireEvent.click(box);
    expect(unsaved()).toBeNull();
    type("Long-lived access token", "abc");
    expect(unsaved()).toBeInTheDocument();
    type("Long-lived access token", "");
    // Kept whole by the server, as it was before.
    type("Address of Home Assistant", "ha.local");
    expect(unsaved()).toBeInTheDocument();
    vi.spyOn(api, "saveHomeAssistant").mockResolvedValue(kept);
    vi.spyOn(api, "tryHomeAssistant").mockResolvedValue({
      problem: null,
      temperature: null,
    });
    press("Save and try");
    expect(await screen.findByRole("status")).toHaveTextContent("Saved.");
    expect(unsaved()).toBeNull();
    expect(screen.getByLabelText("Address of Home Assistant")).toHaveValue(
      "http://ha.local:8123",
    );
    // "Saved" is not said of what is typed next.
    type("Notification to use (optional)", "notify.other");
    expect(unsaved()).toBeInTheDocument();
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("is in parts, with what waits for the warmth beside its sensor", async () => {
    draw({
      ...linked,
      sensor: "sensor.shed",
      wait_warm: true,
      heater: "switch.heater",
      heater_timer: "timer.heater",
    });
    await screen.findByLabelText("From (°C)");
    expect(
      screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent),
    ).toEqual([
      "Connection",
      "Messages",
      "Temperature",
      "Heater",
      "Fan",
      "Light",
    ]);
    const order = [
      screen.getByLabelText("Script to run at each event (optional)"),
      screen.getByRole("heading", { name: "Temperature" }),
      screen.getByLabelText("Temperature sensor (optional)"),
      screen.getByLabelText("From (°C)"),
      screen.getByRole("heading", { name: "Heater" }),
    ];
    order
      .slice(1)
      .forEach((after, at) =>
        expect(
          order[at].compareDocumentPosition(after) &
            Node.DOCUMENT_POSITION_FOLLOWING,
        ).toBeTruthy(),
      );
  });

  it("does one thing at a time", async () => {
    draw(linked);
    let answer = (_: HomeAssistantLink) => {};
    const save = vi.spyOn(api, "saveHomeAssistant").mockReturnValue(
      new Promise((resolve) => {
        answer = resolve;
      }),
    );
    vi.spyOn(api, "tryHomeAssistant").mockResolvedValue({
      problem: null,
      temperature: null,
    });
    await screen.findByLabelText("Address of Home Assistant");
    press("Save and try");
    press("Save and try");
    press("Remove the link");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(save).toHaveBeenCalledTimes(1);
    // Nothing is entered that the answer would take the place of.
    expect(
      screen.getByLabelText("Script to run at each event (optional)"),
    ).toHaveProperty("readOnly", true);
    await act(async () => answer(linked));
    expect(
      screen.getByLabelText("Script to run at each event (optional)"),
    ).toHaveProperty("readOnly", false);
    await screen.findByRole("status");
  });

  it("tells how the last announcement went", async () => {
    draw({ ...linked, last: { at: 1766750000, problem: "unreachable" } });
    expect(
      await screen.findByText(/Could not be notified on/),
    ).toHaveTextContent("Home Assistant cannot be reached at this address.");
  });

  it("says when prints are not followed", async () => {
    draw({ ...none, prints_followed: false });
    expect(
      await screen.findByText(/Meepearl does not follow prints/),
    ).toBeInTheDocument();
  });

  it("asks for nothing from the Internet", async () => {
    draw(linked, true);
    expect(
      screen.getByText(/from the local network alone/),
    ).toBeInTheDocument();
    expect(api.homeAssistant).not.toHaveBeenCalled();
  });

  it("can be asked again when it could not be read", async () => {
    vi.spyOn(api, "homeAssistant").mockRejectedValueOnce(
      new ApiError(500, "Broken", "internal_error"),
    );
    draw(linked);
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    press("Try again");
    await waitFor(() =>
      expect(
        screen.getByLabelText("Address of Home Assistant"),
      ).toBeInTheDocument(),
    );
  });

  it("keeps what is being typed when something else is changed elsewhere", async () => {
    draw(linked);
    await screen.findByLabelText("Address of Home Assistant");
    type("Script to run at each event (optional)", "script.bell");
    vi.mocked(api.homeAssistant).mockResolvedValue({
      ...linked,
      notify: "notify.tablet",
    });
    fireEvent(window, new Event("visibilitychange"));
    await screen.findByDisplayValue("notify.tablet");
    expect(
      screen.getByLabelText("Script to run at each event (optional)"),
    ).toHaveValue("script.bell");
    expect(screen.getByText("Changes not saved")).toBeInTheDocument();
  });
});
