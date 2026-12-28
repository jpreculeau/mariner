import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MoveDialog } from "./MoveDialog";
import { api, ApiError } from "@/lib/api";
import { toast } from "@/components/ui/sonner";

vi.mock("@/components/ui/sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));

function show(path: string, kind: "file" | "folder" = "file", notNow?: string) {
  const told = { onOpenChange: vi.fn(), onMoved: vi.fn(), notNow };
  const client = new QueryClient();
  const stale = vi.spyOn(client, "invalidateQueries");
  const drawn = (open: boolean) => (
    <QueryClientProvider client={client}>
      <MoveDialog path={path} kind={kind} open={open} {...told} />
    </QueryClientProvider>
  );
  const { rerender } = render(drawn(true));
  return { ...told, stale, close: () => rerender(drawn(false)) };
}

const name = () => screen.getByRole("textbox", { name: "Name" });
const folder = () => screen.getByRole("combobox", { name: "Folder" });
const save = () => screen.getByRole("button", { name: "Save" });
const places = () =>
  screen.getAllByRole("option").map((option) => option.textContent);

describe("MoveDialog", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.mocked(toast.success).mockClear();
    vi.spyOn(api, "folders").mockResolvedValue({
      folders: ["busts", "busts/old", "bust", "keys"],
    });
  });

  it("gives a file another name and another folder", async () => {
    const move = vi
      .spyOn(api, "move")
      .mockResolvedValue({ path: "keys/new.ctb" });
    const told = show("busts/dragon.v2.ctb");
    expect(name()).toHaveValue("dragon.v2");
    expect(folder()).toHaveValue("busts");
    expect(screen.getByText(".ctb")).toBeInTheDocument();
    // Nothing is changed as yet.
    expect(save()).toBeDisabled();
    await screen.findByRole("option", { name: "/keys" });
    fireEvent.change(name(), { target: { value: " new " } });
    fireEvent.change(folder(), { target: { value: "keys" } });
    fireEvent.click(save());
    await waitFor(() =>
      expect(told.onMoved).toHaveBeenCalledWith("keys/new.ctb"),
    );
    expect(move).toHaveBeenCalledWith(
      "busts/dragon.v2.ctb",
      { name: "new.ctb", folder: "keys" },
      { ignoreUnreachablePrinter: false },
    );
    expect(told.onOpenChange).toHaveBeenCalledWith(false);
    expect(toast.success).toHaveBeenCalledWith("Saved as /keys/new.ctb");
    // The lists, and what is known of the prints.
    expect(told.stale.mock.calls.map(([what]) => what?.queryKey)).toEqual([
      ["files"],
      ["history"],
      ["lastPrint"],
    ]);
  });

  it("does not add the end of the name twice", async () => {
    const move = vi.spyOn(api, "move").mockResolvedValue({ path: "b.CTB" });
    show("a.ctb");
    fireEvent.change(name(), { target: { value: "a.ctb" } });
    expect(save()).toBeDisabled();
    fireEvent.change(name(), { target: { value: "b.CTB" } });
    fireEvent.click(save());
    await waitFor(() => expect(move).toHaveBeenCalled());
    expect(move.mock.calls[0][1]).toEqual({ name: "b.CTB", folder: "." });
  });

  it("does not offer to put a folder in itself", async () => {
    show("bust", "folder");
    expect(name()).toHaveValue("bust");
    await screen.findByRole("option", { name: "/keys" });
    expect(places()).toEqual(["Top folder", "/busts", "/busts/old", "/keys"]);
  });

  it("keeps the folder it is in when the others cannot be had", async () => {
    vi.spyOn(api, "folders").mockRejectedValue(new Error("no"));
    show("far/away/a.ctb");
    expect(folder()).toHaveValue("far/away");
    expect(places()).toEqual(["Top folder", "/far/away"]);
  });

  it("says by the fields why it could not be done", async () => {
    vi.spyOn(api, "move").mockRejectedValue(
      new ApiError(400, "It is taken.", "name_taken"),
    );
    const told = show("a.ctb");
    fireEvent.change(name(), { target: { value: "b" } });
    save().focus();
    fireEvent.click(save());
    expect(await screen.findByRole("alert")).toHaveTextContent("It is taken.");
    expect(name()).toHaveFocus();
    expect(name()).toHaveAccessibleDescription(/It is taken/);
    expect(told.onOpenChange).not.toHaveBeenCalled();
    fireEvent.change(name(), { target: { value: "c" } });
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("asks first when the printer does not answer", async () => {
    const move = vi
      .spyOn(api, "move")
      .mockRejectedValueOnce(
        new ApiError(409, "Silent.", "printer_not_answering", "Silent", true),
      )
      .mockResolvedValue({ path: "b.ctb" });
    const told = show("a.ctb");
    fireEvent.change(name(), { target: { value: "b" } });
    fireEvent.click(save());
    fireEvent.click(await screen.findByRole("button", { name: "Save anyway" }));
    await waitFor(() => expect(told.onMoved).toHaveBeenCalledWith("b.ctb"));
    expect(move.mock.calls.map((call) => call[2])).toEqual([
      { ignoreUnreachablePrinter: false },
      { ignoreUnreachablePrinter: true },
    ]);
  });

  it("is asked once however often it is pressed", async () => {
    const move = vi.spyOn(api, "move").mockReturnValue(new Promise(() => {}));
    show("a.ctb");
    fireEvent.change(name(), { target: { value: "b" } });
    const form = name().closest("form")!;
    fireEvent.submit(form);
    fireEvent.submit(form);
    await waitFor(() => expect(move).toHaveBeenCalled());
    expect(move).toHaveBeenCalledTimes(1);
  });

  it("does not ask twice about a printer that does not answer", async () => {
    vi.spyOn(api, "move").mockRejectedValue(
      new ApiError(409, "Silent.", "printer_not_answering", "Silent", true),
    );
    show("a.ctb");
    fireEvent.change(name(), { target: { value: "b" } });
    fireEvent.click(save());
    fireEvent.click(await screen.findByRole("button", { name: "Save anyway" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Silent.");
    expect(screen.queryByRole("button", { name: "Save anyway" })).toBeNull();
  });

  it("leaves it to the form to say that the session is over", async () => {
    const move = vi
      .spyOn(api, "move")
      .mockRejectedValue(new ApiError(401, "Sign in.", "login_required"));
    show("a.ctb");
    fireEvent.change(name(), { target: { value: "b" } });
    fireEvent.click(save());
    await waitFor(() => expect(move).toHaveBeenCalled());
    await waitFor(() => expect(save()).toBeEnabled());
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("has nothing more to ask nor to follow once it is given up", async () => {
    let answer = (_: { path: string }) => {};
    let refuse = (_: Error) => {};
    const move = vi.spyOn(api, "move").mockImplementation(
      () =>
        new Promise((resolve, reject) => {
          answer = resolve;
          refuse = reject;
        }),
    );
    const told = show("a.ctb");
    fireEvent.change(name(), { target: { value: "b" } });
    fireEvent.click(save());
    told.close();
    await act(async () => answer({ path: "b.ctb" }));
    // It was done all the same.
    expect(toast.success).toHaveBeenCalledWith("Saved as /b.ctb");
    expect(told.onMoved).not.toHaveBeenCalled();
    cleanup();

    const again = show("a.ctb");
    fireEvent.change(name(), { target: { value: "b" } });
    fireEvent.click(save());
    again.close();
    expect(move).toHaveBeenCalledTimes(2);
    await act(async () =>
      refuse(
        new ApiError(409, "Silent.", "printer_not_answering", "Silent", true),
      ),
    );
    expect(screen.queryByRole("dialog")).toBeNull();
    cleanup();

    // Refused after all: it is said, there being no form to say it by.
    const third = show("a.ctb");
    fireEvent.change(name(), { target: { value: "b" } });
    fireEvent.click(save());
    third.close();
    await act(async () => refuse(new ApiError(409, "Taken.", "other_code")));
    expect(toast.error).toHaveBeenCalledWith(
      "Taken.",
      expect.stringMatching(/^errors\.error-/),
    );
  });

  it("stays as it is while there is a reason to", () => {
    const move = vi.spyOn(api, "move");
    show("busts", "folder", "Not now.");
    fireEvent.change(name(), { target: { value: "b" } });
    fireEvent.click(save());
    expect(screen.getByRole("alert")).toHaveTextContent("Not now.");
    expect(move).not.toHaveBeenCalled();
  });
});
