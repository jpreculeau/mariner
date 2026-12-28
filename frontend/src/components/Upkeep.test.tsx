import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { FilmNotice, Upkeep, UpkeepDue } from "./Upkeep";
import { toast } from "@/components/ui/sonner";
import { api, ApiError, type UpkeepPart } from "@/lib/api";

vi.mock("@/components/ui/sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));

const part = (more: Partial<UpkeepPart> = {}): UpkeepPart => ({
  // In what is counted: layers for the film, seconds for the others.
  remind_at: more.limit ? more.limit * (more.id ? 3600 : 1) : null,
  id: "film",
  used: 12450,
  secs: 63 * 3600,
  total: 12450,
  unknown: 0,
  since: 1_790_000_000,
  changed: false,
  can_undo: false,
  limit: null,
  due: false,
  while_printing: false,
  counted_to: null,
  ...more,
});
const lit = { id: "screen", used: 5 * 3600 + 1800, secs: 0 } as const;
const fan = { id: "filter", used: 120 * 3600, total: 300 * 3600 } as const;

const draw = (what: JSX.Element, ...parts: UpkeepPart[]) => {
  vi.spyOn(api, "upkeep").mockResolvedValue({ parts });
  return show(what);
};

function show(what: JSX.Element) {
  return render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter>{what}</MemoryRouter>
    </QueryClientProvider>,
  );
}
const button = (name: string | RegExp) => screen.getByRole("button", { name });

describe("the upkeep, in the settings", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("says what each has done, and since when", async () => {
    draw(<Upkeep />, part(), part({ ...lit, unknown: 40 }));
    const [film, glass] = await screen.findAllByRole("listitem");
    expect(film).toHaveTextContent("12,450 layers in 63 h of printing since");
    expect(film).toHaveTextContent("What was done before is not known.");
    expect(film).not.toHaveTextContent("Not counted");
    expect(glass).toHaveTextContent("Lit for 5.5 h");
    expect(glass).toHaveTextContent("Not counted: 40 layers");
  });

  it("shows how far it is to the reminder, where there is one", async () => {
    const { container } = draw(
      <Upkeep />,
      part({ limit: 24900 }),
      part({ ...lit, limit: null }),
    );
    await screen.findAllByRole("listitem");
    const gauges = container.querySelectorAll(".gauge");
    expect(gauges).toHaveLength(1);
    // Said in words beside it.
    expect(gauges[0]).toHaveAttribute("aria-hidden", "true");
    expect(gauges[0].firstElementChild).toHaveStyle({
      transform: "translateX(-50%)",
    });
  });

  it("says when it will remind, in what each is counted in", async () => {
    draw(
      <Upkeep />,
      // Found still good: the reminder is a tenth further than the limit.
      part({ limit: 30000, remind_at: 33000 }),
      part({ ...lit, limit: 2000 }),
      part({ ...fan, limit: null, changed: true }),
    );
    const [film, glass, filter] = await screen.findAllByRole("listitem");
    expect(film).toHaveTextContent("Reminder at 33,000 layers.");
    expect(glass).toHaveTextContent("Reminder at 2000 h.");
    expect(filter).not.toHaveTextContent("Reminder at");
  });

  it("shows that the reminder opens a field here", async () => {
    draw(<Upkeep />, part({ limit: 30000 }));
    const item = await screen.findByRole("listitem");
    const summary = item.querySelector("summary");
    expect(summary).not.toHaveClass("underline");
    expect(summary?.querySelector("svg")).toHaveAttribute(
      "aria-hidden",
      "true",
    );
  });

  it("measures hours against hours, and warns once it is over", async () => {
    const { container } = draw(
      <Upkeep />,
      part({ ...lit, used: 500 * 3600, limit: 2000 }),
      part({ ...fan, used: 450 * 3600, limit: 300, due: true }),
    );
    await screen.findAllByRole("listitem");
    const [glass, filter] = container.querySelectorAll(".gauge");
    expect(glass.firstElementChild).toHaveStyle({
      transform: "translateX(-75%)",
    });
    expect(glass.firstElementChild).toHaveClass("border-signal-ink");
    expect(glass.className).not.toContain("bg-warning");
    // Full, and no further.
    expect(filter.firstElementChild).toHaveStyle({
      transform: "translateX(-0%)",
    });
    expect(filter.className).toContain("bg-warning");
  });

  it("speaks of a filter only once there is one", async () => {
    const { unmount } = draw(
      <Upkeep />,
      part({
        ...fan,
        unknown: 7200,
        while_printing: true,
        counted_to: 1_790_000_000,
      }),
    );
    const item = await screen.findByRole("listitem");
    expect(item).toHaveTextContent("The fan was on for 120 h");
    expect(item).toHaveTextContent("2.0 h that Home Assistant does not");
    expect(item).toHaveTextContent("the printer's own");
    expect(item).toHaveTextContent("the rest is added once Home Assistant");
    expect(screen.queryByRole("button", { name: /^I changed it/ })).toBeNull();
    unmount();
    draw(<Upkeep />, part({ ...fan, limit: 200, changed: true }));
    expect(await screen.findByText("300 h in all.")).toBeInTheDocument();
    expect(button(/^I changed it \(Fan/)).toBeInTheDocument();
  });

  it("keeps after how much to remind, or that there is no reminder", async () => {
    draw(<Upkeep />, part());
    const note = vi
      .spyOn(api, "noteUpkeep")
      .mockResolvedValue({ parts: [part({ limit: 30000 })] });
    const field = await screen.findByLabelText("Remind me after, in layers");
    for (const wrong of ["0", "1.5", "many", "1234567"]) {
      fireEvent.change(field, { target: { value: wrong } });
      fireEvent.click(button("Save"));
      expect(await screen.findByRole("alert")).toHaveTextContent(
        "whole number",
      );
      expect(field).toHaveFocus();
    }
    expect(note).not.toHaveBeenCalled();
    expect(field).toHaveAttribute("aria-invalid", "true");
    fireEvent.change(field, { target: { value: "30 000" } });
    fireEvent.click(button("Save"));
    expect(await screen.findByText("Saved.")).toBeInTheDocument();
    expect(note).toHaveBeenLastCalledWith("film", { limit: 30000 });
    await waitFor(() => expect(field).toHaveValue("30000"));
    // As the page writes it.
    fireEvent.change(field, { target: { value: "10,000" } });
    expect(field).toHaveAttribute("aria-invalid", "false");
    fireEvent.click(button("Save"));
    await waitFor(() =>
      expect(note).toHaveBeenLastCalledWith("film", { limit: 10000 }),
    );
    fireEvent.change(field, { target: { value: "" } });
    fireEvent.click(button("Save"));
    await waitFor(() =>
      expect(note).toHaveBeenLastCalledWith("film", { limit: null }),
    );
  });

  it("notes a change once, and takes it back", async () => {
    draw(<Upkeep />, part());
    let done = (_: { parts: UpkeepPart[] }) => {};
    const note = vi
      .spyOn(api, "noteUpkeep")
      .mockReturnValueOnce(new Promise((resolve) => (done = resolve)))
      .mockResolvedValue({ parts: [part()] });
    await screen.findByRole("listitem");
    fireEvent.click(button(/^I changed it \(Film/));
    fireEvent.click(button(/^I changed it \(Film/));
    expect(note.mock.calls).toEqual([["film", { changed: true }]]);
    await act(async () =>
      done({ parts: [part({ used: 0, changed: true, can_undo: true })] }),
    );
    const item = screen.getByRole("listitem");
    await waitFor(() =>
      expect(item).toHaveTextContent("since it was changed on"),
    );
    expect(item).toHaveTextContent("Film of the vat0 layers");
    expect(within(item).getByRole("status")).toHaveTextContent("Noted");
    fireEvent.click(button(/Take that back/));
    await waitFor(() => expect(item).toHaveTextContent("12,450 layers"));
    expect(note).toHaveBeenLastCalledWith("film", { undo: true });
    expect(button(/^I changed it \(Film/)).toHaveFocus();
    expect(screen.queryByRole("button", { name: /Take that back/ })).toBeNull();
  });

  it("says what went wrong", async () => {
    draw(<Upkeep />, part());
    vi.spyOn(api, "noteUpkeep").mockRejectedValue(
      new ApiError(404, "Gone.", "upkeep_not_found"),
    );
    await screen.findByRole("listitem");
    fireEvent.click(button(/^I changed it \(Film/));
    expect(await screen.findByRole("alert")).toHaveTextContent("Gone.");
  });

  it("says when nothing is counted", async () => {
    draw(<Upkeep />);
    expect(await screen.findByText(/Nothing is counted/)).toBeInTheDocument();
  });

  it("can be asked again when it could not be read", async () => {
    const { unmount } = draw(<Upkeep />, part());
    unmount();
    vi.mocked(api.upkeep).mockRejectedValueOnce(new Error("no"));
    show(<Upkeep />);
    fireEvent.click(await screen.findByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("listitem")).toBeInTheDocument();
  });
});

describe("the reminders", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("are on the dashboard once due, and not before", async () => {
    const { container, unmount } = draw(<UpkeepDue />, part({ limit: 20000 }));
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)));
    expect(container).toBeEmptyDOMElement();
    unmount();
    draw(<UpkeepDue />, part({ limit: 1, due: true }), part({ ...lit }));
    const said = await screen.findByRole("region", { name: "Upkeep" });
    expect(said).toHaveTextContent("look for scratches");
    expect(said).not.toHaveTextContent("faint");
    expect(within(said).getByRole("link")).toHaveAttribute(
      "href",
      "/settings/upkeep",
    );
  });

  it("go once it was said that it is still good", async () => {
    vi.mocked(toast.success).mockClear();
    draw(<UpkeepDue />, part({ limit: 1, due: true }));
    const note = vi
      .spyOn(api, "noteUpkeep")
      .mockResolvedValue({ parts: [part({ limit: 1, remind_at: 13_695 })] });
    fireEvent.click(await screen.findByRole("button", { name: /^Still good/ }));
    await waitFor(() => expect(screen.queryByRole("region")).toBeNull());
    expect(note.mock.calls).toEqual([["film", { good: true }]]);
    expect(toast.success).toHaveBeenCalledWith(
      "Noted: you will be reminded again a little later.",
    );
  });

  it("are not asked about before they are due", async () => {
    draw(<Upkeep />, part({ limit: 20000 }));
    await screen.findByRole("listitem");
    expect(screen.queryByRole("button", { name: /^Still good/ })).toBeNull();
  });

  it("come to a dashboard that is left open", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    draw(<UpkeepDue />, part({ limit: 20000 }));
    await act(() => vi.advanceTimersByTimeAsync(1000));
    vi.mocked(api.upkeep).mockResolvedValue({
      parts: [part({ limit: 1, due: true })],
    });
    await act(() => vi.advanceTimersByTimeAsync(61_000));
    expect(screen.getByText(/look for scratches/)).toBeInTheDocument();
    vi.useRealTimers();
  });

  it.each([
    ["nothing without a limit", null, false, null],
    ["nothing while there is enough left", 12551, false, null],
    ["that this print gets there", 12550, false, "will reach the 12,550"],
    ["that it is there already", 12000, true, "look for scratches"],
  ])("say before a print: %s", async (_, limit, due, said) => {
    const { container } = draw(
      <FilmNotice layers={100} />,
      part({ limit, due }),
    );
    // Long enough for what was read to be drawn.
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)));
    if (said) expect(container).toHaveTextContent(said);
    else expect(container).toBeEmptyDOMElement();
  });
});
