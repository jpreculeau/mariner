import { describe, it, expect, vi, beforeEach } from "vitest";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { CameraPictures } from "./CameraPictures";
import { Cameras } from "./Cameras";
import {
  api,
  ApiError,
  type CameraNow,
  type CameraProblem,
  type CameraSettings,
} from "@/lib/api";
import { AccessContext, type AccessState } from "@/lib/access";
import { I18nContext, i18nFor } from "@/lib/i18n";
import { en } from "@/lib/i18n/en";

const plate: CameraNow = {
  id: "a1",
  name: "Plate",
  taken_at: 1767268800,
  problem: null,
};
const none: CameraSettings = { cameras: [], most: 4 };
const one: CameraSettings = {
  cameras: [
    {
      id: "a1",
      name: "Plate",
      kind: "network",
      address: "http://camera.local/a.jpg",
      address_cut: true,
    },
  ],
  most: 4,
};

let client: QueryClient;
function draw(part: JSX.Element, fromInternet = false, lang?: "fr") {
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <AccessContext.Provider value={{ fromInternet } as AccessState}>
        {lang ? (
          <I18nContext.Provider value={i18nFor(lang, vi.fn())}>
            {part}
          </I18nContext.Provider>
        ) : (
          part
        )}
      </AccessContext.Provider>
    </QueryClientProvider>,
  );
}

const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
const press = (name: string) =>
  fireEvent.click(screen.getByRole("button", { name }));

let made: number;
let revoked: string[];

beforeEach(() => {
  vi.restoreAllMocks();
  made = 0;
  revoked = [];
  URL.createObjectURL = vi.fn(() => `blob:${++made}`);
  URL.revokeObjectURL = vi.fn((url: string) => void revoked.push(url));
  vi.spyOn(api, "timelapse").mockReturnValue(new Promise(() => {}));
  vi.spyOn(api, "growth").mockReturnValue(new Promise(() => {}));
  vi.spyOn(api, "cameras").mockResolvedValue({ cameras: [plate] });
  vi.spyOn(api, "cameraPicture").mockResolvedValue(new Blob(["x"]));
});

describe("CameraPictures", () => {
  it("shows nothing where there is no camera", async () => {
    const asked = vi.spyOn(api, "cameras").mockResolvedValue({ cameras: [] });
    const { container } = draw(<CameraPictures />);
    await waitFor(() => expect(asked).toHaveBeenCalled());
    expect(container).toBeEmptyDOMElement();
  });

  it("shows what each camera sees, and when", async () => {
    draw(<CameraPictures />);
    const picture = await screen.findByRole("img", {
      name: "What the camera Plate sees",
    });
    expect(picture).toHaveAttribute("src", "blob:1");
    expect(screen.getByText(/^Taken on/)).toBeVisible();
    expect(api.cameraPicture).toHaveBeenCalledWith("a1");
  });

  it("keeps a picture until the next, then lets go of it", async () => {
    draw(<CameraPictures />);
    await screen.findByRole("img");
    let give = (_: Blob) => {};
    vi.mocked(api.cameraPicture).mockReturnValue(
      new Promise((resolve) => (give = resolve)),
    );
    act(() => {
      client.setQueryData(["cameras"], {
        cameras: [{ ...plate, taken_at: plate.taken_at! + 20 }],
      });
    });
    expect(screen.getByRole("img")).toHaveAttribute("src", "blob:1");
    expect(revoked).toEqual([]);
    await act(async () => give(new Blob(["y"])));
    await waitFor(() =>
      expect(screen.getByRole("img")).toHaveAttribute("src", "blob:2"),
    );
    expect(revoked).toEqual(["blob:1"]);
  });

  it("says that the first picture is on its way", async () => {
    vi.mocked(api.cameras).mockResolvedValue({
      cameras: [{ ...plate, taken_at: null }],
    });
    draw(<CameraPictures />);
    expect(await screen.findByText(/on its way/)).toBeVisible();
    expect(api.cameraPicture).not.toHaveBeenCalled();
  });

  it.each(
    Object.keys(en)
      .filter((key) => key.startsWith("cameras.problem."))
      .map((key) => key.slice("cameras.problem.".length) as CameraProblem),
  )("says what is wrong, not an old picture: %s", async (problem) => {
    draw(<CameraPictures />);
    await screen.findByRole("img");
    act(() => {
      client.setQueryData(["cameras"], {
        cameras: [{ ...plate, taken_at: null, problem }],
      });
    });
    expect(
      await screen.findByText(en[`cameras.problem.${problem}`]),
    ).toBeVisible();
    expect(screen.queryByRole("img")).toBeNull();
  });
});

describe("Cameras", () => {
  it("adds a camera of the network, and shows what it sees", async () => {
    vi.spyOn(api, "cameraSettings").mockResolvedValue(none);
    const add = vi.spyOn(api, "addCamera").mockResolvedValue(one);
    draw(<Cameras />);
    await screen.findByLabelText("Name of the camera");
    expect(api.cameras).not.toHaveBeenCalled();
    type("Name of the camera", "Plate");
    type("Address of the picture", "camera.local/a.jpg?p=x");
    press("Add this camera");
    expect(await screen.findByRole("status")).toHaveTextContent("Camera added");
    expect(add).toHaveBeenCalledWith({
      name: "Plate",
      kind: "network",
      address: "camera.local/a.jpg?p=x",
    });
    // What may be a password does not stay in the page.
    expect(screen.getByLabelText("Address of the picture")).toHaveValue("");
    expect(screen.getByText("http://camera.local/a.jpg?…")).toBeVisible();
    expect(await screen.findByRole("img")).toBeVisible();
  });

  it("adds a camera of the ribbon", async () => {
    vi.spyOn(api, "cameraSettings").mockResolvedValue(none);
    const add = vi.spyOn(api, "addCamera").mockResolvedValue(none);
    draw(<Cameras />);
    fireEvent.click(await screen.findByLabelText(/ribbon connector/));
    expect(screen.queryByLabelText("Address of the picture")).toBeNull();
    type("Name of the camera", "Vat");
    type("Number of the camera", "1");
    fireEvent.click(screen.getByLabelText("The camera is upside down"));
    press("Add this camera");
    await screen.findByRole("status");
    expect(add).toHaveBeenCalledWith({
      name: "Vat",
      kind: "ribbon",
      number: 1,
      upside_down: true,
    });
  });

  it("asks for what is missing before anything is sent", async () => {
    vi.spyOn(api, "cameraSettings").mockResolvedValue(none);
    const add = vi.spyOn(api, "addCamera");
    draw(<Cameras />);
    type(
      (await screen.findByLabelText("Name of the camera")) &&
        "Name of the camera",
      "Plate",
    );
    press("Add this camera");
    expect(screen.getByRole("alert")).toHaveTextContent("every field");
    expect(add).not.toHaveBeenCalled();
  });

  it("keeps what was typed when it is refused", async () => {
    vi.spyOn(api, "cameraSettings").mockResolvedValue(none);
    vi.spyOn(api, "addCamera").mockRejectedValue(
      new ApiError(400, "Nothing was changed: no.", "camera_not_valid"),
    );
    draw(<Cameras />, false, "fr");
    await screen.findByLabelText("Nom de la caméra");
    type("Nom de la caméra", "Plateau");
    type("Adresse de l'image", "ftp://x");
    press("Ajouter cette caméra");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Rien n'a été changé",
    );
    expect(screen.getByLabelText("Adresse de l'image")).toHaveValue("ftp://x");
  });

  it("removes a camera, and leaves focus in its part", async () => {
    vi.spyOn(api, "cameraSettings").mockResolvedValue(one);
    const remove = vi.spyOn(api, "removeCamera").mockResolvedValue(none);
    draw(<Cameras />);
    const listed = within(await screen.findByRole("list"));
    fireEvent.click(listed.getByRole("button", { name: "Remove Plate" }));
    expect(await screen.findByRole("status")).toHaveTextContent("removed");
    expect(remove).toHaveBeenCalledWith("a1");
    expect(screen.queryByRole("list")).toBeNull();
    expect(screen.getByText(/^Optional\./)).toHaveFocus();
  });

  it("does not go on choosing a camera that was removed", async () => {
    const other = { ...one.cameras[0], id: "b2", name: "Vat" };
    vi.spyOn(api, "cameraSettings").mockResolvedValue({
      cameras: [...one.cameras, other],
      most: 4,
    });
    vi.spyOn(api, "removeCamera").mockResolvedValue({
      cameras: [other],
      most: 4,
    });
    vi.spyOn(api, "timelapse").mockResolvedValue({
      camera: null,
      secs: 15,
      shortest_secs: 5,
      longest_secs: 60,
      can_be_made: true,
      prints_followed: true,
      problem: null,
    });
    draw(<Cameras />);
    await screen.findByLabelText("Camera of the timelapse");
    type("Camera of the timelapse", "a1");
    expect(screen.getByLabelText(/Length of the video/)).toBeVisible();
    press("Remove Plate");
    await screen.findByText(/removed/);
    await screen.findByLabelText("Camera of the timelapse");
    expect(screen.queryByLabelText(/Length of the video/)).toBeNull();
  });

  it("leaves focus in its part once there is no room for another", async () => {
    vi.spyOn(api, "cameraSettings").mockResolvedValue({ ...none, most: 1 });
    vi.spyOn(api, "addCamera").mockResolvedValue({ ...one, most: 1 });
    draw(<Cameras />);
    await screen.findByLabelText("Name of the camera");
    type("Name of the camera", "Plate");
    type("Address of the picture", "camera.local");
    screen.getByRole("button", { name: "Add this camera" }).focus();
    press("Add this camera");
    await screen.findByRole("status");
    expect(screen.queryByLabelText("Name of the camera")).toBeNull();
    expect(screen.getByText(/^Optional\./)).toHaveFocus();
  });

  it("offers no more than there can be", async () => {
    vi.spyOn(api, "cameraSettings").mockResolvedValue({ ...one, most: 1 });
    draw(<Cameras />);
    await screen.findByRole("list");
    expect(screen.queryByRole("button", { name: /Add/ })).toBeNull();
  });

  it("is for the local network alone", () => {
    const asked = vi.spyOn(api, "cameraSettings");
    draw(<Cameras />, true);
    expect(screen.getByText(/local network alone/)).toBeVisible();
    expect(asked).not.toHaveBeenCalled();
  });

  it("offers to ask again when Meepearl does not say", async () => {
    vi.spyOn(api, "cameraSettings")
      .mockRejectedValueOnce(new ApiError(500, "Broken", "internal_error"))
      .mockResolvedValue(none);
    draw(<Cameras />);
    expect(await screen.findByRole("alert")).toBeVisible();
    press("Try again");
    expect(await screen.findByLabelText("Name of the camera")).toBeVisible();
  });
});
