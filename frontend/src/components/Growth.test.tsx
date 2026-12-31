import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Growth } from "./Growth";
import {
  api,
  ApiError,
  type CameraSettings,
  type GrowthSettings,
} from "@/lib/api";

const cameras: CameraSettings["cameras"] = [
  { id: "a1", name: "Vat", kind: "ribbon", number: 0, upside_down: false },
];
const off: GrowthSettings = {
  camera: null,
  can_be_made: true,
  prints_followed: true,
  watching: false,
  why_not: null,
};
const on: GrowthSettings = { ...off, camera: "a1" };
const LABEL = "Camera that watches the prints";

function draw(settings: GrowthSettings) {
  vi.spyOn(api, "growth").mockResolvedValue(settings);
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <Growth cameras={cameras} />
    </QueryClientProvider>,
  );
  return screen.findByLabelText(LABEL);
}
const save = () =>
  fireEvent.click(screen.getByRole("button", { name: /^Save/ }));

beforeEach(() => vi.restoreAllMocks());

describe("Growth", () => {
  it("is off until a camera is chosen, and says that it is not tried", async () => {
    const saved = vi.spyOn(api, "saveGrowth").mockResolvedValue(on);
    const select = await draw(off);
    expect(select).toHaveValue("");
    expect(screen.getByText(/not tried on a real print yet/)).toBeVisible();
    // Nor that it covers the beginning, where another choice does.
    expect(screen.getByText(/nothing of the first 45 mm/)).toBeVisible();
    expect(screen.getByRole("link", { name: "What to do?" })).toHaveAttribute(
      "href",
      "?help=screens.help-holds",
    );
    fireEvent.change(select, { target: { value: "a1" } });
    save();
    expect(await screen.findByRole("status")).toHaveTextContent("next print");
    expect(saved).toHaveBeenCalledWith("a1");
    expect(select).toHaveValue("a1");
  });

  it("can be switched off again", async () => {
    const saved = vi.spyOn(api, "saveGrowth").mockResolvedValue(off);
    fireEvent.change(await draw(on), { target: { value: "" } });
    save();
    await screen.findByRole("status");
    expect(saved).toHaveBeenCalledWith(null);
  });

  it("says that the print is watched, or why it cannot be", async () => {
    await draw({ ...on, watching: true });
    expect(screen.getByText(/^The print under way is compared/)).toBeVisible();
  });

  it.each([
    ["late", /under way already/],
    ["short", /too low/],
    ["changed", /too unlike the first one/],
    ["not_read", /computer could not read the picture/],
    ["no_answer", /did not finish its answer/],
  ] as const)("says why it cannot: %s", async (why_not, said) => {
    await draw({ ...on, watching: true, why_not });
    const shown = screen.getByText(/cannot be watched just now/);
    expect(shown).toHaveTextContent(said);
    expect(shown.parentElement).toHaveAttribute("aria-live", "polite");
    expect(screen.queryByText(/^The print under way is compared/)).toBeNull();
  });

  it("says that the program is missing before a print is lost", async () => {
    await draw({ ...on, can_be_made: false });
    expect(screen.getByText(/apt install ffmpeg/)).toBeVisible();
  });

  it("says nothing of a print where no camera is chosen", async () => {
    await draw({ ...off, can_be_made: false, why_not: "late" });
    expect(document.querySelector("[aria-live=polite]")).toBeEmptyDOMElement();
  });

  it("says that prints are not followed", async () => {
    await draw({ ...off, prints_followed: false });
    expect(screen.getByText(/does not follow the prints/)).toBeVisible();
  });

  it("says what was refused", async () => {
    vi.spyOn(api, "saveGrowth").mockRejectedValue(
      new ApiError(400, "No.", "growth_not_valid"),
    );
    await draw(on);
    save();
    expect(await screen.findByRole("alert")).toHaveTextContent("No.");
  });
});
