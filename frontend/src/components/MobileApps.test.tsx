import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MobileApps } from "./MobileApps";
import { ApiError, api, type AppsAnswer } from "@/lib/api";
import { AccessContext, type AccessState } from "@/lib/access";

const off: AppsAnswer = {
  enabled: false,
  running: false,
  problem: null,
  port: 5001,
  https: false,
  keys: [],
  most: 20,
  requests: [],
};
const on = { ...off, enabled: true, running: true };
const key = {
  id: "k1",
  name: "OctoPod",
  given_at: 1750000000,
  last_used: null,
};

function draw(answer: AppsAnswer, fromInternet = false) {
  const asked = vi.spyOn(api, "apps").mockResolvedValue(answer);
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <AccessContext.Provider value={{ fromInternet } as AccessState}>
        <MobileApps />
      </AccessContext.Provider>
    </QueryClientProvider>,
  );
  return asked;
}
const press = async (name: string) =>
  fireEvent.click(await screen.findByRole("button", { name }));

describe("MobileApps", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("gives the address once it is on", async () => {
    draw(off);
    const change = vi.spyOn(api, "switchApps").mockResolvedValue(on);
    const box = await screen.findByRole("checkbox", {
      name: "Answer these applications",
    });
    expect(box).not.toBeChecked();
    expect(screen.queryByText(/:5001/)).toBeNull();
    fireEvent.click(box);
    expect(await screen.findByText("http://localhost:5001")).toBeVisible();
    expect(change).toHaveBeenCalledWith(true);
    expect(screen.getByText(/travels unencrypted/)).toBeVisible();
  });

  it("copies the address", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    draw({ ...on, https: true });
    await press("Copy");
    expect(writeText).toHaveBeenCalledWith("https://localhost:5001");
    vi.unstubAllGlobals();
  });

  it("copies the address of a page without HTTPS too", async () => {
    const copied: string[] = [];
    document.execCommand = vi.fn(() => {
      copied.push(`${getSelection()}`);
      return true;
    });
    draw(on);
    await press("Copy");
    await waitFor(() => expect(copied).toEqual(["http://localhost:5001"]));
    Reflect.deleteProperty(document, "execCommand");
  });

  it("says why the applications are not answered", async () => {
    draw({ ...on, running: false, problem: "port_in_use" });
    expect(await screen.findByText(/Port 5001 is taken/)).toBeVisible();
    expect(screen.queryByText("http://localhost:5001")).toBeNull();
  });

  it("shows a key it made until told it is noted", async () => {
    draw(on);
    const make = vi
      .spyOn(api, "makeAppKey")
      .mockResolvedValue({ ...on, keys: [key], key: "SECRET" });
    fireEvent.change(await screen.findByLabelText("Name of the application"), {
      target: { value: " OctoPod " },
    });
    await press("Make a key");
    expect(await screen.findByText("SECRET")).toBeVisible();
    expect(make).toHaveBeenCalledWith("OctoPod");
    // The field went with the focus: it is on what to do next.
    expect(
      screen.getByRole("button", {
        name: "Copy",
        description: "Key to type in the application",
      }),
    ).toHaveFocus();
    await press("Done");
    expect(screen.queryByText("SECRET")).toBeNull();
    expect(screen.getByText("OctoPod")).toBeVisible();
  });

  it("asks before it takes a key back", async () => {
    // Also when the switch is off: the key is still kept.
    draw({ ...off, keys: [key] });
    const remove = vi.spyOn(api, "removeAppKey").mockResolvedValue(off);
    await press("Take back the key of “OctoPod”");
    expect(await screen.findByRole("dialog")).toBeVisible();
    expect(remove).not.toHaveBeenCalled();
    await press("Take back");
    await waitFor(() => expect(remove).toHaveBeenCalledWith("k1"));
    await waitFor(() => expect(screen.queryByText("OctoPod")).toBeNull());
  });

  it("takes back a yes until the key is fetched", async () => {
    const letIn = {
      id: "r1",
      name: "OctoApp",
      from: "192.168.1.30",
      secs_left: 200,
      allowed: true,
    };
    draw({ ...on, requests: [letIn, { ...letIn, id: "r2", allowed: false }] });
    const answer = vi.spyOn(api, "answerApp").mockResolvedValue(on);
    expect(await screen.findAllByText(/yet to fetch its key/)).toHaveLength(1);
    await press("No longer let “OctoApp” in");
    expect(answer).toHaveBeenCalledWith("r1", false);
    await waitFor(() =>
      expect(screen.queryByText(/yet to fetch its key/)).toBeNull(),
    );
    expect(document.activeElement).toHaveTextContent(/See on a phone/);
  });

  it("says what was refused", async () => {
    draw(on);
    vi.spyOn(api, "switchApps").mockRejectedValue(
      new ApiError(500, "", "internal"),
    );
    fireEvent.click(await screen.findByRole("checkbox"));
    expect(await screen.findByRole("alert")).toBeVisible();
    expect(screen.getByRole("checkbox")).toBeChecked();
  });

  it("is not for the Internet", () => {
    const asked = draw(on, true);
    expect(screen.getByText(/local network alone/)).toBeVisible();
    expect(asked).not.toHaveBeenCalled();
  });
});
