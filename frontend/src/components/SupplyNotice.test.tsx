import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { SupplyNotice } from "./SupplyNotice";
import { api, ApiError, type SupplyWeakened } from "@/lib/api";
import { toast } from "@/components/ui/sonner";

vi.mock("@/components/ui/sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));

const at = (hour: number, minute: number) =>
  Math.floor(new Date().setHours(hour, minute, 0, 0) / 1000);

const weakened: SupplyWeakened = {
  id: "one",
  file: "dragon.ctb",
  times: 3,
  at_least: false,
  first_at: at(10, 32),
  last_at: at(11, 5),
};

function show(seen?: SupplyWeakened, underWay = true) {
  const client = new QueryClient();
  const asked = vi.spyOn(client, "invalidateQueries");
  render(
    <QueryClientProvider client={client}>
      <SupplyNotice weakened={seen} underWay={underWay} />
    </QueryClientProvider>,
  );
  return asked;
}

describe("SupplyNotice", () => {
  beforeEach(() => vi.clearAllMocks());

  it("takes no room while there is nothing to say", () => {
    show();
    expect(screen.getByRole("status")).toBeEmptyDOMElement();
  });

  it("says when, how often, and what to do once the print is over", () => {
    show(weakened);
    const said = screen.getByRole("status");
    expect(said).toHaveTextContent("weakened during this print");
    expect(said).toHaveTextContent("dragon.ctb");
    expect(said).toHaveTextContent(/3 times, from 10:32.* to 11:05/);
    expect(said).toHaveTextContent("Leave the print to its end first.");
    expect(said).toHaveTextContent("never both at once");
    expect(screen.getByRole("link", { name: "What to do?" })).toHaveAttribute(
      "href",
      "?help=troubleshooting.help-under-voltage",
    );
  });

  it("says after the print that it was the last one", () => {
    show({ ...weakened, times: 1 }, false);
    const said = screen.getByRole("status");
    expect(said).toHaveTextContent("weakened during the last print");
    expect(said).toHaveTextContent(/Once, at 10:32/);
    expect(said).not.toHaveTextContent("Leave the print");
  });

  it("does not claim to have counted all where Meepearl restarted", () => {
    show({ ...weakened, times: 1, at_least: true });
    expect(screen.getByText(/^At least once, at 10:32/)).toBeVisible();
  });

  it("is said to be read, once however often that is pressed", async () => {
    const seen = vi.spyOn(api, "supplySeen").mockResolvedValue();
    const asked = show(weakened);
    const button = screen.getByRole("button", { name: "Understood" });
    fireEvent.click(button);
    fireEvent.click(button);
    await waitFor(() =>
      expect(asked).toHaveBeenCalledWith({ queryKey: ["printStatus"] }),
    );
    expect(seen.mock.calls).toEqual([["one"]]);
  });

  it("says that it could not be kept", async () => {
    vi.spyOn(api, "supplySeen").mockRejectedValue(
      new ApiError(500, "Not kept.", "state_not_written"),
    );
    show(weakened);
    fireEvent.click(screen.getByRole("button", { name: "Understood" }));
    await waitFor(() => expect(toast.error).toHaveBeenCalledTimes(1));
  });
});
