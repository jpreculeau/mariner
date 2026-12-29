import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Mqtt } from "./Mqtt";
import { api, type MqttLink } from "@/lib/api";
import { AccessContext, type AccessState } from "@/lib/access";

const none: MqttLink = {
  enabled: false,
  host: "",
  port: 1883,
  secured: false,
  user: "",
  topic: "meepearl",
  discovery: true,
  matterbridge: false,
  language: "en",
  password_set: false,
  prints_followed: true,
  last: null,
};
const linked = {
  ...none,
  enabled: true,
  host: "broker.local",
  user: "me",
  password_set: true,
};

function draw(link: MqttLink, fromInternet = false) {
  vi.spyOn(api, "mqtt").mockResolvedValue(link);
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <AccessContext.Provider value={{ fromInternet } as AccessState}>
        <Mqtt />
      </AccessContext.Provider>
    </QueryClientProvider>,
  );
}
const press = async (name: string) =>
  fireEvent.click(await screen.findByRole("button", { name }));
const type = async (label: string, value: string) =>
  fireEvent.change(await screen.findByLabelText(label), { target: { value } });

describe("Mqtt", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("asks nothing of whoever has no broker", async () => {
    draw(none);
    expect(await screen.findByText(/Meepearl only speaks there/)).toBeVisible();
    expect(screen.queryByRole("textbox")).toBeNull();
  });

  it("is saved, then tried", async () => {
    draw(none);
    const save = vi.spyOn(api, "saveMqtt").mockResolvedValue(linked);
    vi.spyOn(api, "tryMqtt").mockResolvedValue({ problem: null });
    await press("Set up MQTT");
    expect(screen.getByLabelText("Address of the broker")).toHaveFocus();
    await press("Save and try");
    expect(screen.getByRole("alert")).toHaveTextContent("Give the address");
    expect(save).not.toHaveBeenCalled();
    await type("Address of the broker", "broker.local");
    fireEvent.click(screen.getByLabelText("Secured connection (TLS)"));
    expect(screen.getByLabelText("Port")).toHaveValue("8883");
    await type("User (optional)", "me");
    await type("Password (optional)", "secret");
    fireEvent.click(screen.getByLabelText(/Appear in Matterbridge/));
    await press("Save and try");
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent(
        "The broker answers",
      ),
    );
    expect(save.mock.calls).toEqual([
      [
        {
          enabled: true,
          host: "broker.local",
          port: 8883,
          secured: true,
          user: "me",
          password: "secret",
          topic: "meepearl",
          discovery: true,
          matterbridge: true,
          language: "en",
        },
      ],
    ]);
    // Not kept in the page.
    expect(screen.getByLabelText("Password (optional)")).toHaveValue("");
  });

  it("does not touch a password that is kept, and says what is wrong", async () => {
    draw(linked);
    const save = vi.spyOn(api, "saveMqtt").mockResolvedValue(linked);
    vi.spyOn(api, "tryMqtt").mockResolvedValue({ problem: "refused" });
    expect(await screen.findByText(/One is kept/)).toBeVisible();
    await press("Save and try");
    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent("refuses Meepearl"),
    );
    expect(save.mock.calls[0][0]).not.toHaveProperty("password");
    await type("Port", "1884");
    expect(screen.getByText(/type it again/)).toBeVisible();
  });

  it("says that the broker was not told", async () => {
    draw({ ...linked, last: { at: 1_790_000_000, problem: "unreachable" } });
    expect(await screen.findByText(/There is no broker/)).toBeVisible();
  });

  it("is removed with its password", async () => {
    draw(linked);
    const save = vi.spyOn(api, "saveMqtt").mockResolvedValue(none);
    await press("Remove the link");
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("is removed"),
    );
    expect(screen.getByLabelText("Address of the broker")).toHaveFocus();
    expect(save).toHaveBeenCalledWith({
      enabled: false,
      host: "",
      user: "",
      password: "",
    });
  });

  it("is not set up from the Internet", () => {
    draw(linked, true);
    expect(screen.getByText(/from the local network alone/)).toBeVisible();
    expect(api.mqtt).not.toHaveBeenCalled();
  });
});
