import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { HomeKit } from "./HomeKit";
import { api, type HomeKitLink } from "@/lib/api";
import { AccessContext, type AccessState } from "@/lib/access";

const off: HomeKitLink = {
  enabled: false,
  possible: true,
  paired: null,
  code: null,
  problem: null,
  prints_followed: true,
};
const waits = {
  ...off,
  enabled: true,
  paired: false,
  code: "123-45-678",
};
const paired = { ...off, enabled: true, paired: true };

function draw(link: HomeKitLink, fromInternet = false) {
  const asked = vi.spyOn(api, "homeKit").mockResolvedValue(link);
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <AccessContext.Provider value={{ fromInternet } as AccessState}>
        <HomeKit />
      </AccessContext.Provider>
    </QueryClientProvider>,
  );
  return asked;
}
const press = async (name: string) =>
  fireEvent.click(await screen.findByRole("button", { name }));

describe("HomeKit", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("shows the code until an iPhone is paired", async () => {
    const asked = draw(off);
    const save = vi
      .spyOn(api, "saveHomeKit")
      .mockResolvedValue({ ...off, enabled: true });
    await press("Show it in Home");
    expect(await screen.findByText(/Getting ready/)).toBeVisible();
    expect(save).toHaveBeenCalledWith(true, "en");
    expect(screen.getByText(/^Show the printer in/)).toHaveFocus();
    asked.mockResolvedValue(waits);
    expect(
      await screen.findByText("123-45-678", {}, { timeout: 4000 }),
    ).toBeVisible();
    asked.mockResolvedValue(paired);
    expect(
      await screen.findByText(/The printer is in Home/, {}, { timeout: 4000 }),
    ).toBeVisible();
    expect(screen.queryByText("123-45-678")).toBeNull();
  }, 10_000);

  it("asks before it takes a paired printer away", async () => {
    draw(paired);
    const save = vi.spyOn(api, "saveHomeKit").mockResolvedValue(off);
    await press("Remove from Home");
    expect(save).not.toHaveBeenCalled();
    await press("Remove from Home");
    await waitFor(() => expect(save).toHaveBeenCalledWith(false, "en"));
    expect(
      await screen.findByRole("button", { name: "Show it in Home" }),
    ).toBeVisible();
  });

  it("says what is wrong", async () => {
    draw({ ...off, enabled: true, problem: "OSError", prints_followed: false });
    expect(await screen.findByText(/cannot be shown in Home/)).toBeVisible();
    expect(screen.getByText(/Prints are not followed/)).toBeVisible();
  });

  it("is not for the Internet", () => {
    const asked = draw(off, true);
    expect(screen.getByText(/local network alone/)).toBeVisible();
    expect(asked).not.toHaveBeenCalled();
  });

  it("asks before it forgets a phone it may know", async () => {
    draw({ ...off, enabled: true, problem: "OSError" });
    const save = vi.spyOn(api, "saveHomeKit").mockResolvedValue(off);
    await press("Remove from Home");
    expect(await screen.findByRole("dialog")).toBeVisible();
    expect(save).not.toHaveBeenCalled();
  });

  it("says where it cannot be", async () => {
    draw({ ...off, possible: false });
    expect(await screen.findByText(/takes a 64-bit system/)).toBeVisible();
    expect(screen.queryByRole("button")).toBeNull();
  });
});
