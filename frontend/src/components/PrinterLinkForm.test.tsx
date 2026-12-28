import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { PrinterLinkForm } from "./PrinterLinkForm";
import { api, ApiError } from "@/lib/api";
import { supportedKinds } from "@/lib/kinds";
import { toast } from "@/components/ui/sonner";

vi.mock("@/components/ui/sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));

function show(kind = "serial", address = "") {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <PrinterLinkForm link={{ kind, address }} />
    </QueryClientProvider>,
  );
}
const answers = (state: string) =>
  vi
    .spyOn(api, "printStatus")
    .mockResolvedValue({ state, selected_file: "", progress: 0 });
const save = () =>
  fireEvent.click(screen.getByRole("button", { name: "Save and try" }));

describe("PrinterLinkForm", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.mocked(toast.error).mockClear();
    vi.mocked(toast.success).mockClear();
  });

  it("asks for an address over the network alone", () => {
    show();
    expect(screen.queryByLabelText("Address of the printer")).toBeNull();
    fireEvent.change(
      screen.getByLabelText("How Meepearl reaches the printer"),
      {
        target: { value: "sdcp" },
      },
    );
    expect(screen.getByLabelText("Address of the printer")).toBeRequired();
    expect(screen.getByText(/not been tried on a real printer/)).toBeVisible();
  });

  it("asks for the password of a printer that has one, and forgets it", async () => {
    const kept = vi.spyOn(api, "saveSettings").mockResolvedValue({
      printer_link: { kind: "prusa_sl1", address: "p.lan", password_set: true },
    } as Awaited<ReturnType<typeof api.saveSettings>>);
    answers("IDLE");
    show("odyssey", "p.lan");
    expect(screen.queryByLabelText("Password of the printer")).toBeNull();
    fireEvent.change(
      screen.getByLabelText("How Meepearl reaches the printer"),
      {
        target: { value: "prusa_sl1" },
      },
    );
    const field = screen.getByLabelText("Password of the printer");
    expect(field).toHaveAttribute("type", "password");
    fireEvent.change(field, { target: { value: "s3cret" } });
    save();
    await waitFor(() => expect(toast.success).toHaveBeenCalled());
    expect(field).toHaveValue("");
    save();
    await waitFor(() => expect(kept).toHaveBeenCalledTimes(2));
    const there = { kind: "prusa_sl1", address: "p.lan" };
    expect(kept.mock.calls.map(([sent]) => sent)).toEqual([
      { printer_link: { ...there, password: "s3cret" } },
      { printer_link: there },
    ]);
  });

  it("goes by the kinds of file the other printer takes", async () => {
    const told = document.createElement("meta");
    told.name = "supported-extensions";
    told.content = ".ctb";
    document.head.append(told);
    vi.spyOn(api, "saveSettings").mockResolvedValue({
      supported_extensions: [".sl1"],
    } as Awaited<ReturnType<typeof api.saveSettings>>);
    answers("IDLE");
    show("odyssey", "192.0.2.4");
    save();
    await waitFor(() => expect(toast.success).toHaveBeenCalled());
    expect(supportedKinds()).toEqual([".sl1"]);
    told.remove();
  });

  it("keeps it, and says whether the printer answers", async () => {
    const kept = vi
      .spyOn(api, "saveSettings")
      .mockResolvedValue({} as Awaited<ReturnType<typeof api.saveSettings>>);
    answers("IDLE");
    show("sdcp", "192.0.2.4");
    save();
    save();
    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith("Saved. The printer answers."),
    );
    expect(kept).toHaveBeenCalledExactlyOnceWith({
      printer_link: { kind: "sdcp", address: "192.0.2.4" },
    });
    answers("CLOSED");
    save();
    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(
        expect.stringMatching(/^Saved, but the printer does not answer/),
      ),
    );
  });

  it("says why it was not kept, and tries nothing", async () => {
    vi.spyOn(api, "saveSettings").mockRejectedValue(
      new ApiError(400, "Nothing was changed.", "setting_not_valid"),
    );
    const asked = answers("IDLE");
    show("sdcp", "a/b");
    save();
    await waitFor(() => expect(toast.error).toHaveBeenCalled());
    expect(asked).not.toHaveBeenCalled();
  });
});
