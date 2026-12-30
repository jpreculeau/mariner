import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Updates } from "./Updates";
import { api, ApiError, type Updates as UpdatesNow } from "@/lib/api";

const now = (more: Partial<UpdatesNow> = {}): UpdatesNow => ({
  possible: true,
  under_way: false,
  phase: null,
  version: null,
  ...more,
});

function show(given: UpdatesNow) {
  vi.spyOn(api, "updates").mockResolvedValue(given);
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <Updates around={(shown) => <section>{shown}</section>} />
    </QueryClientProvider>,
  );
}
const press = async (name: string) =>
  fireEvent.click(await screen.findByRole("button", { name }));

describe("the update of Meepearl", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("is not there where it cannot be made", async () => {
    const { container } = show(now({ possible: false }));
    await vi.waitFor(() => expect(api.updates).toHaveBeenCalled());
    expect(container).toBeEmptyDOMElement();
  });

  it("looks for a version, says what will happen, and installs it", async () => {
    const look = vi
      .spyOn(api, "lookForUpdate")
      .mockResolvedValue({ available: "2.1.0" });
    const install = vi
      .spyOn(api, "installUpdate")
      .mockResolvedValue(now({ under_way: true }));
    show(now());
    await press("Look for a newer version");
    expect(
      await screen.findByText("Version 2.1.0 is available."),
    ).toBeVisible();
    expect(screen.getByRole("link", { name: "What is new" })).toHaveAttribute(
      "href",
      "https://github.com/jpreculeau/meepearl/releases/tag/v2.1.0",
    );
    expect(install).not.toHaveBeenCalled();
    await press("Update");
    expect(await screen.findByText(/Leave the printer on/)).toBeVisible();
    expect(screen.queryByRole("button")).toBeNull();
    expect(look).toHaveBeenCalledTimes(1);
    expect(install).toHaveBeenCalledTimes(1);
  });

  it("says that there is none newer", async () => {
    vi.spyOn(api, "lookForUpdate").mockResolvedValue({ available: null });
    show(now());
    await press("Look for a newer version");
    expect(
      await screen.findByText("This is the newest version."),
    ).toBeVisible();
  });

  it("says why not now, and leaves the button", async () => {
    vi.spyOn(api, "lookForUpdate").mockResolvedValue({ available: "2.1.0" });
    vi.spyOn(api, "installUpdate").mockRejectedValue(
      new ApiError(409, "The printer is printing.", "update_printing"),
    );
    show(now());
    await press("Look for a newer version");
    await press("Update");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The printer is printing.",
    );
    expect(screen.getByRole("button", { name: "Update" })).toBeVisible();
  });

  it.each([
    ["done", "Meepearl was updated to version 2.1.0."],
    ["undone", "version 2.1.0 was put back"],
    ["interrupted", "goes on from there"],
    ["untrusted", "not signed by the makers"],
    ["no_space", "not enough room"],
  ])("says how the last one ended: %s", async (phase, words) => {
    show(now({ phase, version: "2.1.0" }));
    expect(await screen.findByRole("status")).toHaveTextContent(words);
  });

  it.each(["none", "a phase of another version"])(
    "says nothing of an ending there is nothing to say of: %s",
    async (phase) => {
      show(now({ phase }));
      await screen.findByRole("button", { name: "Look for a newer version" });
      expect(screen.getByRole("status")).toBeEmptyDOMElement();
    },
  );

  it("goes on being followed by the Meepearl that comes back", async () => {
    show(now({ under_way: true, phase: "checking", version: "2.1.0" }));
    expect(await screen.findByText(/Leave the printer on/)).toBeVisible();
  });
});
