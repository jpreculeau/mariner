import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { GrowthNotice } from "./GrowthNotice";
import { api, ApiError, type NotGrowing } from "@/lib/api";
import { toast } from "@/components/ui/sonner";

vi.mock("@/components/ui/sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));

const stopped: NotGrowing = {
  id: "one",
  file: "dragon.ctb",
  since: Math.floor(new Date().setHours(10, 32, 0, 0) / 1000),
};

function show(seen?: NotGrowing, underWay = true) {
  const client = new QueryClient();
  const asked = vi.spyOn(client, "invalidateQueries");
  render(
    <QueryClientProvider client={client}>
      <GrowthNotice stopped={seen} underWay={underWay} />
    </QueryClientProvider>,
  );
  return asked;
}

describe("GrowthNotice", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(api, "cameras").mockResolvedValue({
      cameras: [{ id: "a1", name: "Vat", taken_at: null, problem: null }],
    });
  });

  it("takes no room, and asks no camera, while there is nothing to say", () => {
    show();
    expect(screen.getByRole("status")).toBeEmptyDOMElement();
    expect(api.cameras).not.toHaveBeenCalled();
  });

  it("says what was seen, that the print goes on, and leads to the pictures", async () => {
    show(stopped);
    const said = screen.getByRole("status");
    expect(said).toHaveTextContent("sees nothing growing under the plate");
    expect(said).toHaveTextContent("dragon.ctb");
    expect(said).toHaveTextContent(/Noticed at 10:32/);
    expect(said).toHaveTextContent("pauses and stops nothing");
    expect(screen.getByRole("link", { name: "What to do?" })).toHaveAttribute(
      "href",
      "?help=cameras.help-not-growing",
    );
    expect(
      await screen.findByRole("link", { name: "See the pictures" }),
    ).toHaveAttribute("href", "#pictures");
    // To pause or to stop is asked where it always is.
    expect(screen.getAllByRole("button")).toHaveLength(1);
  });

  it("says after the print that it was the last one", () => {
    show(stopped, false);
    const said = screen.getByRole("status");
    expect(said).toHaveTextContent("during the last print");
    expect(said).toHaveTextContent("before the next print");
  });

  it("is put away, once however often that is pressed", async () => {
    const seen = vi.spyOn(api, "growthSeen").mockResolvedValue();
    const asked = show(stopped);
    const button = screen.getByRole("button", { name: "Seen" });
    fireEvent.click(button);
    fireEvent.click(button);
    await waitFor(() =>
      expect(asked).toHaveBeenCalledWith({ queryKey: ["printStatus"] }),
    );
    expect(seen.mock.calls).toEqual([["one"]]);
  });

  it("says that it could not be kept", async () => {
    vi.spyOn(api, "growthSeen").mockRejectedValue(
      new ApiError(500, "Not kept.", "state_not_written"),
    );
    show(stopped);
    fireEvent.click(screen.getByRole("button", { name: "Seen" }));
    await waitFor(() => expect(toast.error).toHaveBeenCalledTimes(1));
  });
});
