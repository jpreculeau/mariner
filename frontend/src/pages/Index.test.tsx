import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { toast } from "@/components/ui/sonner";
import { api, ApiError } from "@/lib/api";
import Index from "./Index";

function renderIndex() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <Index />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("Index print controls", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(api, "printStatus").mockResolvedValue({
      state: "PAUSED",
      selected_file: "benchy.ctb",
      progress: 10,
      current_layer: 10,
      layer_count: 100,
      print_time_secs: 3600,
      time_left_secs: 3240,
    });
  });

  it("says why Resume was refused while the plate is still lifting", async () => {
    vi.spyOn(api, "printerCommand").mockRejectedValue(
      new ApiError(
        409,
        "Conflict",
        "Printer Busy",
        "The printer is still lifting the build plate; try again in a few seconds.",
      ),
    );
    const error = vi.spyOn(toast, "error");
    renderIndex();

    fireEvent.click(await screen.findByText("Resume"));

    await waitFor(() =>
      expect(error).toHaveBeenCalledWith("Could not resume the print", {
        description:
          "The printer is still lifting the build plate; try again in a few seconds.",
      }),
    );
    expect(api.printerCommand).toHaveBeenCalledWith("resume_print");
  });

  it("resumes without a message when the printer accepts", async () => {
    vi.spyOn(api, "printerCommand").mockResolvedValue();
    const error = vi.spyOn(toast, "error");
    renderIndex();

    fireEvent.click(await screen.findByText("Resume"));

    await waitFor(() =>
      expect(api.printerCommand).toHaveBeenCalledWith("resume_print"),
    );
    await waitFor(() => expect(api.printStatus).toHaveBeenCalledTimes(2));
    expect(error).not.toHaveBeenCalled();
  });

  it("shows the error message when Pause fails without a backend reason", async () => {
    vi.mocked(api.printStatus).mockResolvedValue({
      state: "PRINTING",
      selected_file: "benchy.ctb",
      progress: 10,
      current_layer: 10,
      layer_count: 100,
      print_time_secs: 3600,
      time_left_secs: 3240,
    });
    vi.spyOn(api, "printerCommand").mockRejectedValue(
      new Error("Failed to fetch"),
    );
    const error = vi.spyOn(toast, "error");
    renderIndex();

    fireEvent.click(await screen.findByText("Pause"));

    await waitFor(() =>
      expect(error).toHaveBeenCalledWith("Could not pause the print", {
        description: "Failed to fetch",
      }),
    );
    expect(api.printerCommand).toHaveBeenCalledWith("pause_print");
  });

  it("still reports a failed Cancel when the error has no message", async () => {
    vi.spyOn(api, "printerCommand").mockRejectedValue("offline");
    const error = vi.spyOn(toast, "error");
    renderIndex();

    fireEvent.click(await screen.findByText("Cancel"));

    await waitFor(() =>
      expect(error).toHaveBeenCalledWith("Could not cancel the print", {
        description: undefined,
      }),
    );
    expect(api.printerCommand).toHaveBeenCalledWith("cancel_print");
  });
});
