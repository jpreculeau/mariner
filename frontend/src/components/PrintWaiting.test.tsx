import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { PrintWaiting } from "./PrintWaiting";
import { api, ApiError, type PrintWaits } from "@/lib/api";
import { toast } from "@/components/ui/sonner";

vi.mock("@/components/ui/sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));

const nothing: PrintWaits = { waiting: null, ended: null };
const waits: PrintWaits = {
  waiting: {
    id: "one",
    file: "busts/a.ctb",
    temperature: { degrees: 18.4, unit: "°C" },
    from: 22,
    to: 35,
    ends_at: 1_800_000_000,
    heats: true,
    steady_in: null,
  },
  ended: null,
};
const ended = (
  why: NonNullable<PrintWaits["ended"]>["why"],
  heater_left_on = false,
): PrintWaits => ({
  waiting: null,
  ended: { id: "two", file: "a.ctb", why, heater_left_on },
});

function show(first: PrintWaits, then: PrintWaits = nothing) {
  const content = document.createElement("main");
  content.id = "content";
  content.tabIndex = -1;
  document.body.replaceChildren(content);
  vi.spyOn(api, "waiting").mockResolvedValue(then).mockResolvedValueOnce(first);
  const { container } = render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <PrintWaiting />
    </QueryClientProvider>,
    { container: content.appendChild(document.createElement("div")) },
  );
  return { container, content };
}
const press = async (name: string) => {
  const button = await screen.findByRole("button", { name });
  button.focus();
  fireEvent.click(button);
};

describe("a print that waits for the right temperature", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.mocked(toast.error).mockClear();
    vi.mocked(toast.success).mockClear();
  });

  it("is not spoken of where there is none", async () => {
    const { container } = show(nothing);
    await waitFor(() => expect(api.waiting).toHaveBeenCalled());
    expect(container).toHaveTextContent("");
  });

  it("is shown with the temperature, and until when it waits", async () => {
    show(waits);
    const region = await screen.findByRole("region", {
      name: "Waiting for the right temperature",
    });
    expect(region).toHaveTextContent("busts/a.ctb");
    expect(region).toHaveTextContent("It is 18.4 °C, for 22 to 35 °C.");
    expect(region).toHaveTextContent(/given up at \d/);
  });

  it("says when it starts, once it is warm", async () => {
    show({ ...waits, waiting: { ...waits.waiting!, steady_in: 185 } });
    expect(await screen.findByText(/The print starts in 3m/)).toBeVisible();
  });

  it("says when it starts, where that was asked", async () => {
    show({
      ...waits,
      waiting: {
        ...waits.waiting!,
        temperature: null,
        starts_at: Math.floor(Date.now() / 1000) + 7200,
        warms: false,
      },
    });
    const region = await screen.findByRole("region", {
      name: "Print set for later",
    });
    expect(region).toHaveTextContent(/It starts around \d/);
    expect(region).not.toHaveTextContent("warm enough");
  });

  it("says that a print set for later is to be warm as well", async () => {
    show({
      ...waits,
      waiting: { ...waits.waiting!, starts_at: 1_799_990_000, warms: true },
    });
    expect(await screen.findByText(/to be warm enough as well/)).toBeVisible();
  });

  it("says that the heater is still to come on", async () => {
    show({
      ...waits,
      waiting: {
        ...waits.waiting!,
        starts_at: 1_799_990_000,
        warms: true,
        will_heat: true,
      },
    });
    expect(
      await screen.findByText(/The heater comes on a little before/),
    ).toBeVisible();
  });

  it("is given up, once however often that is pressed", async () => {
    let done = () => {};
    const cancel = vi
      .spyOn(api, "cancelWaiting")
      .mockReturnValue(new Promise((resolve) => (done = resolve)));
    const { content } = show(waits);
    await press("Give up");
    await press("Give up");
    await press("Print now");
    expect(cancel.mock.calls).toEqual([["one"]]);
    await act(async () => done());
    await waitFor(() =>
      expect(screen.queryByRole("button", { name: "Give up" })).toBeNull(),
    );
    // What had focus is gone.
    await waitFor(() => expect(content).toHaveFocus());
  });

  it("recommends neither to print in the cold nor to give up", async () => {
    show(waits);
    const now = await screen.findByRole("button", { name: "Print now" });
    expect(now.className).toBe(
      screen.getByRole("button", { name: "Give up" }).className,
    );
  });

  it("is started without waiting", async () => {
    const start = vi.spyOn(api, "startWaiting").mockResolvedValue();
    show(waits);
    await press("Print now");
    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith("Print started"),
    );
    expect(start).toHaveBeenCalledWith("one", "busts/a.ctb");
  });

  it("says when the file goes to the printer first", async () => {
    vi.spyOn(api, "startWaiting").mockResolvedValue({ sending: true });
    show(waits);
    await press("Print now");
    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith(
        "Sending the file to the printer",
      ),
    );
  });

  it("shows how much of the file the printer has", async () => {
    const give = vi.spyOn(api, "cancelWaiting").mockResolvedValue();
    show({
      ...nothing,
      sending: { id: "three", file: "busts/a.ctb", sent: 439, size: 1000 },
    });
    expect(await screen.findByText(/^43% sent\./)).toBeVisible();
    expect(screen.getByRole("progressbar")).toHaveAccessibleName(
      "Sending the file to the printer",
    );
    await press("Give up");
    await waitFor(() => expect(give).toHaveBeenCalledWith("three"));
  });

  it("says that the printer did not take the file", async () => {
    show(ended("not_sent"));
    expect(
      await screen.findByText("The printer did not take the whole file."),
    ).toBeVisible();
  });

  it("is looked at again and again", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      show(waits, ended("too_long"));
      await screen.findByRole("button", { name: "Give up" });
      await act(async () => {
        await vi.advanceTimersByTimeAsync(6_000);
      });
      expect(await screen.findByText("Not printed: a.ctb")).toBeVisible();
    } finally {
      vi.useRealTimers();
    }
  });

  it("says why it could not be given up", async () => {
    vi.spyOn(api, "cancelWaiting").mockRejectedValue(
      new ApiError(409, "Too late.", "wait_started"),
    );
    show(waits);
    await press("Give up");
    await waitFor(() => expect(toast.error).toHaveBeenCalled());
    expect(api.waiting).toHaveBeenCalledTimes(2);
  });

  it("says why it was not started, until that was read", async () => {
    const read = vi.spyOn(api, "cancelWaiting").mockResolvedValue();
    show(ended("too_hot", true));
    const said = await screen.findByText("Not printed: a.ctb");
    expect(screen.getByRole("status")).toContainElement(said);
    expect(screen.getByRole("status")).toHaveTextContent(
      "It got too hot. The heater could not be switched off: go and see it.",
    );
    await press("Understood");
    await waitFor(() =>
      expect(screen.queryByText("Not printed: a.ctb")).toBeNull(),
    );
    expect(read).toHaveBeenCalledWith("two");
  });

  it("does not say that it was not started when that is not known", async () => {
    show(ended("unsure"));
    expect(await screen.findByText("Maybe started: a.ctb")).toBeVisible();
  });
});
