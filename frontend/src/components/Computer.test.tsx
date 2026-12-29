import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Computer } from "./Computer";
import { toast } from "@/components/ui/sonner";
import { AccessContext, type AccessState } from "@/lib/access";
import { api, ApiError } from "@/lib/api";

vi.mock("@/components/ui/sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));

/** Ask for it, and give the button that carries it out. */
async function ask(name: string) {
  fireEvent.click(screen.getByRole("button", { name }));
  await screen.findByRole("dialog");
  return screen.getByRole("button", { name });
}

describe("the computer Meepearl runs on", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.mocked(toast.error).mockClear();
    vi.mocked(toast.success).mockClear();
  });

  it.each([
    ["Shut down", "hostShutdown", "The computer is shutting down."],
    ["Restart", "hostReboot", /restarting/i],
  ] as const)("is asked to %s once confirmed", async (name, call, said) => {
    const sent = vi.spyOn(api, call).mockResolvedValue();
    render(<Computer />);
    const confirm = await ask(name);
    expect(screen.getByRole("button", { name: "Cancel" })).toHaveFocus();
    expect(sent).not.toHaveBeenCalled();
    fireEvent.click(confirm);
    fireEvent.click(confirm);
    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith(expect.stringMatching(said)),
    );
    expect(sent.mock.calls).toEqual([[false]]);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("is not stopped under a print unless that is said to be lost", async () => {
    const sent = vi
      .spyOn(api, "hostShutdown")
      .mockRejectedValueOnce(
        new ApiError(409, "A print is under way.", "print_would_be_lost"),
      )
      .mockResolvedValue();
    render(<Computer />);
    fireEvent.click(await ask("Shut down"));
    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent("it would be lost"),
    );
    // Pressing on, at the same place, does nothing.
    const confirm = screen.getByRole("button", { name: "Shut down" });
    fireEvent.click(confirm);
    expect(sent).toHaveBeenCalledTimes(1);
    expect(toast.error).not.toHaveBeenCalled();
    fireEvent.click(
      screen.getByRole("checkbox", { name: "I accept that the print is lost" }),
    );
    fireEvent.click(confirm);
    await waitFor(() => expect(toast.success).toHaveBeenCalled());
    expect(sent.mock.calls).toEqual([[false], [true]]);
  });

  it("says that it is at work, for the printer may be long to answer", async () => {
    vi.spyOn(api, "hostShutdown").mockReturnValue(new Promise(() => {}));
    render(<Computer />);
    const confirm = await ask("Shut down");
    const said = screen.getByRole("status");
    expect(said).toBeEmptyDOMElement();
    fireEvent.click(confirm);
    expect(said).toHaveTextContent("One moment…");
  });

  it("asks anew each time it is opened", async () => {
    vi.spyOn(api, "hostShutdown").mockRejectedValue(
      new ApiError(409, "A print is under way.", "print_would_be_lost"),
    );
    render(<Computer />);
    fireEvent.click(await ask("Shut down"));
    fireEvent.click(await screen.findByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await ask("Shut down");
    expect(screen.queryByRole("checkbox")).toBeNull();
  });

  it("says so when the host refuses", async () => {
    vi.spyOn(api, "hostShutdown").mockRejectedValue(
      new ApiError(503, "It did not accept.", "host_command_refused"),
    );
    render(<Computer />);
    fireEvent.click(await ask("Shut down"));
    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(
        "It did not accept.",
        expect.stringMatching(/^errors\.error-/),
      ),
    );
    expect(toast.success).not.toHaveBeenCalled();
  });

  it("does not take an answer that did not come for either", async () => {
    vi.spyOn(api, "hostReboot").mockRejectedValue(
      new ApiError(0, "Meepearl cannot be reached.", "network"),
    );
    render(<Computer />);
    fireEvent.click(await ask("Restart"));
    await waitFor(() => expect(toast.error).toHaveBeenCalled());
    expect(toast.error).not.toHaveBeenCalledWith("Meepearl cannot be reached.");
    expect(toast.success).not.toHaveBeenCalled();
  });

  it("leaves it to the form to say that the session is over", async () => {
    const sent = vi
      .spyOn(api, "hostShutdown")
      .mockRejectedValue(new ApiError(401, "Sign in.", "login_required"));
    render(<Computer />);
    fireEvent.click(await ask("Shut down"));
    await waitFor(() => expect(sent).toHaveBeenCalled());
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(toast.error).not.toHaveBeenCalled();
  });

  it("is not offered where it would be refused", () => {
    render(
      <AccessContext.Provider value={{ hostCommands: false } as AccessState}>
        <Computer />
      </AccessContext.Provider>,
    );
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByText(/local network/)).toBeInTheDocument();
  });
});
