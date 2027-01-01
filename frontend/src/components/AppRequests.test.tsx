import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AppRequests } from "./AppRequests";
import { Toaster } from "@/components/ui/sonner";
import { ApiError, api, type AppsAnswer } from "@/lib/api";
import { AccessContext, type AccessState } from "@/lib/access";

const none: AppsAnswer = {
  enabled: true,
  running: true,
  problem: null,
  port: 5001,
  https: false,
  keys: [],
  most: 20,
  requests: [],
};
const asking = {
  ...none,
  requests: [
    {
      id: "a1",
      name: "OctoApp",
      from: "192.168.1.30",
      secs_left: 200,
      allowed: false,
    },
  ],
};

function draw(answer: AppsAnswer, fromInternet = false) {
  const asked = vi.spyOn(api, "apps").mockResolvedValue(answer);
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <Toaster />
      <AccessContext.Provider value={{ fromInternet } as AccessState}>
        <AppRequests />
        <main id="content" tabIndex={-1} />
      </AccessContext.Provider>
    </QueryClientProvider>,
  );
  return asked;
}
const question = "“OctoApp” asks to follow your prints, from 192.168.1.30";

/** Press what can be pressed once the question has been there a moment. */
const press = async (name: string) => {
  const [button] = await screen.findAllByRole("button", { name });
  await waitFor(
    () => expect(button).toHaveAttribute("aria-disabled", "false"),
    { timeout: 2000 },
  );
  fireEvent.click(button);
};

describe("AppRequests", () => {
  beforeEach(() => vi.restoreAllMocks());

  it.each([
    ["Allow", true],
    ["Refuse", false],
  ])("%s answers the application", async (name, allow) => {
    draw(asking);
    // Let in, it is still told of until it has fetched its key.
    const answer = vi.spyOn(api, "answerApp").mockResolvedValue({
      ...none,
      requests: allow ? [{ ...asking.requests[0], allowed: true }] : [],
    });
    expect(
      await screen.findByRole("heading", { name: question }),
    ).toBeVisible();
    expect(answer).not.toHaveBeenCalled();
    await press(name);
    await waitFor(() => expect(answer).toHaveBeenCalledWith("a1", allow));
    await waitFor(() =>
      expect(screen.queryByRole("heading", { name: question })).toBeNull(),
    );
    expect(screen.getByRole("main")).toHaveFocus();
  });

  it("goes on to what is still asked", async () => {
    const other = { ...asking.requests[0], id: "b2", name: "OctoPod" };
    draw({ ...none, requests: [...asking.requests, other] });
    vi.spyOn(api, "answerApp").mockResolvedValue({
      ...none,
      requests: [other],
    });
    await screen.findByRole("heading", { name: question });
    await press("Allow");
    await waitFor(() =>
      expect(screen.queryByRole("heading", { name: question })).toBeNull(),
    );
    expect(document.activeElement).toHaveTextContent(
      /“OctoPod” asks to follow/,
    );
  });

  it("says that it is no longer asked, and drops it", async () => {
    const asked = draw(asking);
    vi.spyOn(api, "answerApp").mockRejectedValue(
      new ApiError(409, "It no longer waits.", "app_request_gone"),
    );
    await screen.findByRole("heading", { name: question });
    asked.mockResolvedValue(none);
    await press("Allow");
    expect(await screen.findByText(/no longer waits/)).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.queryByRole("heading", { name: question })).toBeNull(),
    );
  });

  it("says so where the question is out of sight, until it is answered", async () => {
    const dialog = document.createElement("div");
    dialog.setAttribute("role", "dialog");
    document.body.append(dialog);
    draw(asking);
    const notice = /Answer it at the top of the page/;
    expect(await screen.findByText(notice)).toBeInTheDocument();
    dialog.remove();
    vi.spyOn(api, "answerApp").mockResolvedValue(none);
    await press("Allow");
    await waitFor(() => expect(screen.queryByText(notice)).toBeNull());
  });

  it("does not take for an answer a tap meant for what was there", async () => {
    const other = { ...asking.requests[0], id: "b2", name: "OctoPod" };
    draw({ ...none, requests: [...asking.requests, other] });
    const answer = vi
      .spyOn(api, "answerApp")
      .mockResolvedValue({ ...none, requests: [other] });
    fireEvent.click(
      (await screen.findAllByRole("button", { name: "Allow" }))[0],
    );
    expect(answer).not.toHaveBeenCalled();
    // Nor a second tap for the one that comes up in its place.
    await press("Allow");
    await waitFor(() =>
      expect(screen.queryByRole("heading", { name: question })).toBeNull(),
    );
    fireEvent.click(screen.getByRole("button", { name: "Allow" }));
    expect(answer).toHaveBeenCalledTimes(1);
  });

  it("does not ask again of one that is let in", async () => {
    const asked = draw({
      ...none,
      requests: [{ ...asking.requests[0], allowed: true }],
    });
    await waitFor(() => expect(asked).toHaveBeenCalled());
    expect(screen.queryByRole("button", { name: "Allow" })).toBeNull();
  });

  it("asks nothing from the Internet", () => {
    expect(draw(asking, true)).not.toHaveBeenCalled();
  });
});
