import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { PrintViews } from "./PrintViews";
import { api, ApiError, type CameraNow } from "@/lib/api";
import * as extent from "@/lib/extent";

const plate: CameraNow = {
  id: "a1",
  name: "Plate",
  taken_at: 1_790_000_000,
  problem: null,
};
const client = () =>
  new QueryClient({ defaultOptions: { queries: { retry: false } } });

function views(props: Partial<Parameters<typeof PrintViews>[0]> = {}) {
  return <PrintViews fileName="a.ctb" layer={12} layers={100} {...props} />;
}
function draw(props = {}, queryClient = client()) {
  const wrapper = ({ children }: { children: React.ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  return render(views(props), { wrapper });
}
const button = (name: string) => screen.findByRole("button", { name });
const large = (name: RegExp) => screen.findByRole("img", { name });

describe("PrintViews", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
    let made = 0;
    URL.createObjectURL = vi.fn(() => `blob:${(made += 1)}`);
    URL.revokeObjectURL = vi.fn();
    vi.spyOn(api, "cameras").mockResolvedValue({ cameras: [plate] });
    vi.spyOn(api, "cameraPicture").mockResolvedValue(new Blob(["c"]));
    vi.spyOn(api, "layerPicture").mockResolvedValue(new Blob(["l"]));
  });

  it("shows the camera large, and the others small", async () => {
    draw();
    expect(await large(/camera Plate/)).toBeInTheDocument();
    expect(await button("Plate")).toHaveAttribute("aria-pressed", "true");
    expect(await button("Layer")).toHaveAttribute("aria-pressed", "false");
    expect(await button("Object")).toHaveAttribute("aria-pressed", "false");
    // Asked for once, whichever way it is shown.
    await waitFor(() =>
      expect(vi.mocked(api.layerPicture).mock.calls).toEqual([["a.ctb", 12]]),
    );
    expect(api.cameraPicture).toHaveBeenCalledTimes(1);
  });

  it("shows the layer large where there is no camera", async () => {
    vi.mocked(api.cameras).mockResolvedValue({ cameras: [] });
    draw();
    expect(await large(/^Layer 12,/)).toBeInTheDocument();
    expect(await button("Layer")).toHaveAttribute("aria-pressed", "true");
  });

  it("puts the one pressed in its place, and keeps it", async () => {
    const { unmount } = draw();
    const layer = await button("Layer");
    layer.focus();
    fireEvent.click(layer);
    expect(await large(/^Layer 12,/)).toBeInTheDocument();
    expect(screen.queryByRole("img", { name: /camera Plate/ })).toBeNull();
    expect(await button("Layer")).toHaveFocus();
    unmount();
    draw();
    expect(await large(/^Layer 12,/)).toBeInTheDocument();
  });

  it("goes back to another when the one kept is no more", async () => {
    localStorage.setItem("mariner.printView", "camera:gone");
    draw();
    expect(await large(/camera Plate/)).toBeInTheDocument();
  });

  it("keeps a layer until the next one is there", async () => {
    vi.mocked(api.cameras).mockResolvedValue({ cameras: [] });
    const { rerender } = draw();
    await large(/^Layer 12,/);
    let give = (_: Blob) => {};
    vi.mocked(api.layerPicture).mockReturnValue(
      new Promise((resolve) => (give = resolve)),
    );
    rerender(views({ layer: 13 }));
    expect(await large(/^Layer 12,/)).toBeInTheDocument();
    give(new Blob(["m"]));
    expect(await large(/^Layer 13,/)).toBeInTheDocument();
    // Another file: what is shown is not of this one.
    vi.mocked(api.layerPicture).mockReturnValue(new Promise(() => {}));
    rerender(views({ layer: 13, fileName: "b.ctb" }));
    expect(await screen.findByText(/on its way/)).toBeInTheDocument();
  });

  it("asks again when told to, and not when it cannot be shown", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.mocked(api.cameras).mockResolvedValue({ cameras: [] });
    vi.mocked(api.layerPicture).mockRejectedValueOnce(
      new ApiError(503, "Later.", "layer_later"),
    );
    const { rerender } = draw();
    await waitFor(() => expect(api.layerPicture).toHaveBeenCalledTimes(1));
    await vi.advanceTimersByTimeAsync(3100);
    expect(await large(/^Layer 12,/)).toBeInTheDocument();
    expect(api.layerPicture).toHaveBeenCalledTimes(2);
    vi.mocked(api.layerPicture).mockRejectedValue(
      new ApiError(404, "No.", "layer_not_shown"),
    );
    rerender(views({ layer: 13 }));
    expect(await screen.findByText(/cannot be shown/)).toBeInTheDocument();
    await vi.advanceTimersByTimeAsync(10_000);
    expect(api.layerPicture).toHaveBeenCalledTimes(3);
    vi.useRealTimers();
  });

  it("lights the object up to where the print is", async () => {
    vi.spyOn(extent, "extentOfImage").mockReturnValue({
      top: 0.2,
      bottom: 0.8,
    });
    vi.mocked(api.cameras).mockResolvedValue({ cameras: [] });
    draw({ fileName: "a.fdg", layer: 25 });
    // Nothing else to show of such a file.
    const object = await large(/^The object/);
    expect(screen.queryByRole("button")).toBeNull();
    const reached = () =>
      object
        .parentElement!.querySelector("[data-reached]")!
        .getAttribute("data-reached");
    // Nothing is said to be done before the picture was looked at.
    expect(reached()).toBe("1.000");
    fireEvent.load(object);
    expect(reached()).toBe("0.650");
    fireEvent.error(object);
    expect(screen.getByText(/has no picture/)).toBeInTheDocument();
    expect(api.layerPicture).not.toHaveBeenCalled();
  });

  it("asks for no layer before the first", async () => {
    vi.mocked(api.cameras).mockResolvedValue({ cameras: [] });
    draw({ layer: 0 });
    expect(await screen.findByText(/on its way/)).toBeInTheDocument();
    expect(api.layerPicture).not.toHaveBeenCalled();
  });
});
