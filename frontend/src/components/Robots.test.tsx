import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RobotAtWork, RobotButtons, RobotDialog } from "./Robots";
import { RobotSettings } from "./RobotSettings";
import { useRobots } from "@/hooks/use-robots";
import { useState } from "react";
import { AccessContext, type AccessState } from "@/lib/access";
import {
  api,
  ApiError,
  type Robot,
  type RobotName,
  type RobotsLook,
} from "@/lib/api";

const lid = { id: "1", name: "Open the lid" };
const rest: RobotsLook = { robots: [lid], working: null, ended: null };
const works: RobotsLook = {
  ...rest,
  working: { id: "o", name: lid.name, why: null },
};
const stuck: RobotsLook = {
  ...rest,
  working: { id: "o", name: lid.name, why: "late" },
};

function within(drawn: React.ReactNode, fromInternet = false) {
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <AccessContext.Provider value={{ fromInternet } as AccessState}>
        {drawn}
      </AccessContext.Provider>
    </QueryClientProvider>,
  );
}
function Home() {
  const look = useRobots();
  const [toAsk, setToAsk] = useState<RobotName | null>(null);
  if (!look) return <p>none</p>;
  return (
    <>
      <RobotAtWork look={look} />
      <RobotButtons look={look} onAsk={setToAsk} />
      {toAsk && <RobotDialog robot={toAsk} onClose={() => setToAsk(null)} />}
    </>
  );
}
const press = async (name: string) =>
  fireEvent.click(await screen.findByRole("button", { name }));
const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

describe("robots on the dashboard", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("asks one only once the question is answered", async () => {
    vi.spyOn(api, "robots").mockResolvedValue(rest);
    const ask = vi.spyOn(api, "askRobot").mockResolvedValue(works);
    within(<Home />);
    await press("Open the lid");
    expect(await screen.findByText(/Is the way clear for it/)).toBeVisible();
    expect(screen.getByRole("button", { name: "Not yet" })).toHaveFocus();
    await press("Not yet");
    expect(ask).not.toHaveBeenCalled();
    await press("Open the lid");
    await press("Yes, ask it");
    expect(await screen.findByText("At work: Open the lid")).toBeVisible();
    expect(ask).toHaveBeenCalledExactlyOnceWith("1");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("says why it is not asked, and lets the question stand", async () => {
    vi.spyOn(api, "robots").mockResolvedValue(rest);
    vi.spyOn(api, "askRobot").mockRejectedValue(
      new ApiError(409, "Not at rest.", "robot_not_ready"),
    );
    within(<Home />);
    await press("Open the lid");
    await press("Yes, ask it");
    expect(await screen.findByRole("alert")).toHaveTextContent("Not at rest.");
    expect(screen.getByRole("dialog")).toBeVisible();
  });

  it("says which one is at work", async () => {
    vi.spyOn(api, "robots").mockResolvedValue(works);
    within(<Home />);
    expect(await screen.findByText("At work: Open the lid")).toBeVisible();
    expect(screen.queryByRole("alert")).toHaveTextContent("");
  });

  it("waits for somebody to go and see", async () => {
    const look = vi.spyOn(api, "robots").mockResolvedValue(stuck);
    const seen = vi.spyOn(api, "robotSeen").mockResolvedValue(stuck);
    within(<Home />);
    expect(await screen.findByText("Go and see: Open the lid")).toBeVisible();
    expect(screen.getByRole("alert")).toHaveTextContent(
      "It did not say in time that it was done. No print can start until you have gone to see.",
    );
    look.mockResolvedValue(rest);
    await press("I have seen to it");
    expect(seen).toHaveBeenCalledExactlyOnceWith("o");
    await waitFor(() => expect(screen.queryByText(/Go and see/)).toBeNull());
  });

  it("says why one was asked for nothing, a reason it does not know too", async () => {
    const ended = { id: "e", name: lid.name, why: "unreachable" };
    vi.spyOn(api, "robots")
      .mockResolvedValueOnce({ ...rest, ended: { ...ended, why: "new" } })
      .mockResolvedValue({ ...rest, ended });
    vi.spyOn(api, "robotSeen").mockResolvedValue(rest);
    within(<Home />);
    expect(await screen.findByText(/does not say more/)).toBeVisible();
    await press("Understood");
    await screen.findByText(/Nothing answers/);
    expect(await screen.findByText("Not done: Open the lid")).toBeVisible();
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Nothing answers at its address. Nothing was asked of it.",
    );
    expect(screen.getByRole("alert")).not.toHaveTextContent(/No print can/);
  });

  it("does not send anybody to see one that works", async () => {
    vi.spyOn(api, "robots").mockResolvedValue({
      ...works,
      ended: { id: "e", name: "Arm", why: "unreachable" },
    });
    within(<Home />);
    expect(await screen.findByText("Not done: Arm")).toBeVisible();
    expect(screen.getByRole("alert")).not.toHaveTextContent(/No print can/);
  });

  it("asks nothing from the Internet", async () => {
    const look = vi.spyOn(api, "robots").mockResolvedValue(rest);
    within(<Home />, true);
    expect(await screen.findByText("none")).toBeVisible();
    expect(look).not.toHaveBeenCalled();
  });
});

describe("the settings of robots", () => {
  const kept: Robot = {
    ...lid,
    target: "http://robot.local/lid",
    key_set: true,
    minutes: 5,
    after: null,
  };
  beforeEach(() => vi.restoreAllMocks());

  it("adds one to those there are", async () => {
    vi.spyOn(api, "robotSettings").mockResolvedValue({
      robots: [kept],
      home_assistant: false,
      prints_followed: true,
    });
    const save = vi.spyOn(api, "saveRobots").mockResolvedValue({
      robots: [kept],
      home_assistant: false,
      prints_followed: true,
    });
    within(<RobotSettings />);
    await press("Add a robot");
    expect(screen.getByLabelText("What it does")).toHaveFocus();
    type("What it does", "Take the plate off");
    type("Script or address", "script.take_off");
    expect(screen.getByText(/Home Assistant is not linked yet/)).toBeVisible();
    expect(screen.queryByLabelText("Key (optional)")).toBeNull();
    type("It is done within", "10");
    type("Ask it automatically", "30");
    await press("Save");
    await waitFor(() => expect(screen.queryByRole("textbox")).toBeNull());
    expect(save).toHaveBeenCalledExactlyOnceWith(
      [
        {
          id: "1",
          name: "Open the lid",
          target: kept.target,
          key: null,
          minutes: 5,
          after: null,
        },
        {
          id: "",
          name: "Take the plate off",
          target: "script.take_off",
          key: "",
          minutes: 10,
          after: 30,
        },
      ],
      [kept],
    );
  });

  it("keeps its key, but not for another address", async () => {
    vi.spyOn(api, "robotSettings").mockResolvedValue({
      robots: [kept],
      home_assistant: true,
      prints_followed: true,
    });
    const save = vi.spyOn(api, "saveRobots").mockResolvedValue({
      robots: [kept],
      home_assistant: true,
      prints_followed: true,
    });
    within(<RobotSettings />);
    await press("Change Open the lid");
    expect(screen.getByText(/One is kept/)).toBeVisible();
    await press("Save");
    await waitFor(() => expect(save).toHaveBeenCalledTimes(1));
    expect(save.mock.calls[0][0][0].key).toBeNull();
    await press("Change Open the lid");
    type("Script or address", "http://other.local/lid");
    expect(screen.getByText(/Type it again/)).toBeVisible();
    await press("Save");
    await waitFor(() => expect(save).toHaveBeenCalledTimes(2));
    expect(save.mock.calls[1][0][0].key).toBe("");
  });

  it("says what is not taken, and keeps what was typed", async () => {
    vi.spyOn(api, "robotSettings").mockResolvedValue({
      robots: [],
      home_assistant: true,
      prints_followed: true,
    });
    vi.spyOn(api, "saveRobots").mockRejectedValue(
      new ApiError(400, "Nothing was changed.", "robots_not_valid"),
    );
    within(<RobotSettings />);
    await press("Add a robot");
    type("What it does", "Lid");
    await press("Save");
    expect(await screen.findByText(/Nothing was changed/)).toBeVisible();
    expect(screen.getByLabelText("What it does")).toHaveValue("Lid");
  });

  it("keeps what was typed for one taken away meanwhile", async () => {
    const said = { home_assistant: true, prints_followed: true };
    const look = vi
      .spyOn(api, "robotSettings")
      .mockResolvedValueOnce({ robots: [kept], ...said })
      .mockResolvedValue({ robots: [], ...said });
    const save = vi
      .spyOn(api, "saveRobots")
      .mockRejectedValueOnce(new ApiError(409, "Meanwhile.", "robots_changed"))
      .mockResolvedValue({ robots: [kept], ...said });
    within(<RobotSettings />);
    await press("Change Open the lid");
    type("What it does", "Lid");
    // Read again without a word: it is still said when it is saved.
    fireEvent(window, new Event("visibilitychange"));
    await waitFor(() => expect(look).toHaveBeenCalledTimes(2));
    await press("Save");
    expect(await screen.findByText(/Meanwhile/)).toBeVisible();
    expect(save.mock.calls[0][1]).toEqual([kept]);
    await waitFor(() => expect(screen.queryByText(/One is kept/)).toBeNull());
    await press("Save");
    await waitFor(() => expect(save).toHaveBeenCalledTimes(2));
    expect(save.mock.calls[1][0].map(({ name }) => name)).toEqual(["Lid"]);
    expect(save.mock.calls[1][1]).toEqual([]);
  });

  it("does not undo what another page changed", async () => {
    const plate = { ...kept, id: "2", name: "Take the plate off", after: 30 };
    const said = { home_assistant: true, prints_followed: true };
    vi.spyOn(api, "robotSettings")
      .mockResolvedValueOnce({ robots: [kept, plate], ...said })
      .mockResolvedValue({ robots: [kept], ...said });
    const save = vi
      .spyOn(api, "saveRobots")
      .mockRejectedValueOnce(
        new ApiError(409, "Changed meanwhile.", "robots_changed"),
      )
      .mockResolvedValue({ robots: [kept], ...said });
    within(<RobotSettings />);
    await press("Change Open the lid");
    type("What it does", "Lid");
    await press("Save");
    expect(await screen.findByText(/Changed meanwhile/)).toBeVisible();
    expect(save.mock.calls[0][1]).toEqual([kept, plate]);
    expect(screen.getByLabelText("What it does")).toHaveValue("Lid");
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Save" })).toHaveAttribute(
        "aria-disabled",
        "false",
      ),
    );
    await press("Save");
    await waitFor(() => expect(save).toHaveBeenCalledTimes(2));
    expect(save.mock.calls[1][0].map(({ name }) => name)).toEqual(["Lid"]);
    expect(save.mock.calls[1][1]).toEqual([kept]);
  });

  it("says when prints are not followed", async () => {
    vi.spyOn(api, "robotSettings").mockResolvedValue({
      robots: [],
      home_assistant: true,
      prints_followed: false,
    });
    within(<RobotSettings />);
    await press("Add a robot");
    expect(screen.queryByText(/Prints are not followed/)).toBeNull();
    type("Ask it automatically", "30");
    expect(screen.getByText(/Prints are not followed/)).toBeVisible();
  });

  it("takes one away", async () => {
    vi.spyOn(api, "robotSettings").mockResolvedValue({
      robots: [kept],
      home_assistant: true,
      prints_followed: true,
    });
    const save = vi.spyOn(api, "saveRobots").mockResolvedValue({
      robots: [],
      home_assistant: true,
      prints_followed: true,
    });
    within(<RobotSettings />);
    await press("Remove Open the lid");
    await waitFor(() => expect(screen.queryByRole("listitem")).toBeNull());
    expect(save).toHaveBeenCalledExactlyOnceWith([], [kept]);
  });

  it("is not there from the Internet", async () => {
    const ask = vi.spyOn(api, "robotSettings");
    within(<RobotSettings />, true);
    expect(await screen.findByText(/local network alone/)).toBeVisible();
    expect(ask).not.toHaveBeenCalled();
  });
});
