import { describe, it, expect, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Timelapse } from "./Timelapse";
import { TimelapseVideo } from "./TimelapseVideo";
import {
  api,
  ApiError,
  type CameraSettings,
  type LastPrint,
  type TimelapseSettings,
} from "@/lib/api";

const cameras: CameraSettings["cameras"] = [
  { id: "a1", name: "Plate", kind: "ribbon", number: 0, upside_down: false },
];
const off: TimelapseSettings = {
  camera: null,
  secs: 15,
  shortest_secs: 5,
  longest_secs: 60,
  can_be_made: true,
  prints_followed: true,
  problem: null,
};
const print = {
  filename: "sub/dragon.v2.ctb",
  timelapse: "f00",
} as LastPrint;

function draw(settings: TimelapseSettings) {
  vi.spyOn(api, "timelapse").mockResolvedValue(settings);
  return render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <Timelapse cameras={cameras} />
    </QueryClientProvider>,
  );
}
const press = (name: string) =>
  fireEvent.click(screen.getByRole("button", { name }));

beforeEach(() => {
  vi.restoreAllMocks();
  URL.createObjectURL = vi.fn(() => "blob:video");
  URL.revokeObjectURL = vi.fn();
});

describe("Timelapse", () => {
  it("is off until a camera is chosen, then keeps it and a length", async () => {
    const save = vi
      .spyOn(api, "saveTimelapse")
      .mockResolvedValue({ ...off, camera: "a1", secs: 30 });
    draw(off);
    const select = await screen.findByLabelText("Camera of the timelapse");
    expect(select).toHaveValue("");
    expect(screen.queryByLabelText(/Length of the video/)).toBeNull();
    fireEvent.change(select, { target: { value: "a1" } });
    fireEvent.change(screen.getByLabelText(/Length of the video/), {
      target: { value: "30" },
    });
    press("Save the timelapse");
    expect(await screen.findByRole("status")).toHaveTextContent("Saved");
    expect(save).toHaveBeenCalledWith({ camera: "a1", secs: 30 });
    expect(select).toHaveValue("a1");
  });

  it("can be switched off again", async () => {
    const save = vi.spyOn(api, "saveTimelapse").mockResolvedValue(off);
    draw({ ...off, camera: "a1" });
    fireEvent.change(await screen.findByLabelText("Camera of the timelapse"), {
      target: { value: "" },
    });
    press("Save the timelapse");
    await screen.findByRole("status");
    expect(save).toHaveBeenCalledWith({ camera: null, secs: 15 });
  });

  it("can be switched off whatever was typed as its length", async () => {
    const save = vi.spyOn(api, "saveTimelapse").mockResolvedValue(off);
    draw({ ...off, camera: "a1" });
    fireEvent.change(await screen.findByLabelText(/Length of the video/), {
      target: { value: "90" },
    });
    fireEvent.change(screen.getByLabelText("Camera of the timelapse"), {
      target: { value: "" },
    });
    press("Save the timelapse");
    await screen.findByRole("status");
    expect(save).toHaveBeenCalledWith({ camera: null, secs: 15 });
  });

  it.each(["", "4", "61", "7.5", "abc"])(
    "sends no length that is not one: %j",
    async (value) => {
      const save = vi.spyOn(api, "saveTimelapse");
      draw({ ...off, camera: "a1" });
      const length = await screen.findByLabelText(/Length of the video/);
      fireEvent.change(length, { target: { value } });
      expect(length).toBeInvalid();
      press("Save the timelapse");
      expect(save).not.toHaveBeenCalled();
    },
  );

  it("says what goes wrong, once it is on", async () => {
    draw({ ...off, camera: "a1", problem: "no_room" });
    const said = await screen.findByText(/less than 500 MB/);
    expect(said).toBeVisible();
    expect(said.parentElement).toHaveAttribute("aria-live", "polite");
  });

  it("says that the program is missing before a print is lost", async () => {
    draw({ ...off, camera: "a1", can_be_made: false });
    expect(await screen.findByText(/apt install ffmpeg/)).toBeVisible();
  });

  it("has the place where it says so before anything goes wrong", async () => {
    draw(off);
    await screen.findByLabelText("Camera of the timelapse");
    expect(document.querySelector("[aria-live=polite]")).toBeEmptyDOMElement();
  });

  it("says that prints are not followed", async () => {
    draw({ ...off, prints_followed: false });
    expect(await screen.findByText(/does not follow the prints/)).toBeVisible();
  });

  it("says what was refused", async () => {
    vi.spyOn(api, "saveTimelapse").mockRejectedValue(
      new ApiError(400, "No.", "timelapse_not_valid"),
    );
    draw({ ...off, camera: "a1" });
    await screen.findByLabelText("Camera of the timelapse");
    press("Save the timelapse");
    expect(await screen.findByRole("alert")).toBeVisible();
  });
});

describe("TimelapseVideo", () => {
  it("is nothing where there is no video", () => {
    const { container } = render(
      <TimelapseVideo print={{ ...print, timelapse: null }} />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("fetches the video once asked, plays it and offers to keep it", async () => {
    const fetched = vi
      .spyOn(api, "timelapseVideo")
      .mockResolvedValue(new Blob(["x"]));
    const { unmount } = render(<TimelapseVideo print={print} />);
    expect(fetched).not.toHaveBeenCalled();
    press("See the video of sub/dragon.v2.ctb");
    const video = await screen.findByLabelText("Video of sub/dragon.v2.ctb");
    expect(video).toHaveAttribute("src", "blob:video");
    expect(video).toHaveFocus();
    expect(fetched).toHaveBeenCalledWith("f00");
    expect(screen.getByRole("link")).toHaveAttribute(
      "download",
      "dragon.v2.mp4",
    );
    unmount();
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:video");
  });

  it("says that it is gone, and can be asked again", async () => {
    vi.spyOn(api, "timelapseVideo").mockRejectedValue(
      new ApiError(404, "There is no video.", "no_timelapse"),
    );
    render(<TimelapseVideo print={print} />);
    press("See the video of sub/dragon.v2.ctb");
    expect(await screen.findByRole("alert")).toHaveTextContent("no video");
    await waitFor(() =>
      expect(screen.getByRole("button")).toHaveTextContent("See the video"),
    );
  });
});
