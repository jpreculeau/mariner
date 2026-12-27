import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { WhichPrinter } from "@/components/WhichPrinter";
import { Toaster } from "@/components/ui/sonner";
import { api, ApiError, type SettingsResponse } from "@/lib/api";
import { LanguageProvider } from "@/lib/i18n";

const one = {
  brand: "Maker",
  model: "One",
  resolution: "3840x2400",
  xyz_size: "192x120x200",
};
const answer = (ask: boolean): SettingsResponse => ({
  settings: {
    printer_profile: ask ? null : one,
    printer_display_name: null,
    uvtools_enabled: true,
    sdcp_enabled: true,
    assume_printer_off: false,
    adhesion_check: false,
  },
  restart_needed: false,
  can_restart: true,
  ask_which_printer: ask,
});

function show(ask = true) {
  vi.spyOn(api, "settings").mockResolvedValue(answer(ask));
  return render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <LanguageProvider>
        <Toaster />
        <main id="content" tabIndex={-1}>
          <WhichPrinter />
        </main>
      </LanguageProvider>
    </QueryClientProvider>,
  );
}
const question = { name: "Which printer is this?" };

describe("WhichPrinter", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(api, "profiles").mockResolvedValue({ profiles: [one], added: [] });
  });

  it("asks nothing where that is known", async () => {
    show(false);
    await waitFor(() => expect(api.settings).toHaveBeenCalled());
    await act(async () => {});
    expect(screen.queryByRole("heading", question)).toBeNull();
    expect(api.profiles).not.toHaveBeenCalled();
  });

  it("asks the same when the models did not come", async () => {
    vi.mocked(api.profiles).mockRejectedValue(new ApiError(503, "x"));
    show();
    expect(
      await screen.findByRole("heading", { ...question, level: 2 }),
    ).toBeVisible();
    expect(screen.getByRole("region", question)).toBeVisible();
    expect(screen.getByRole("button", { name: "Try again" })).toBeVisible();
  });

  it("uses the one chosen, and asks no more", async () => {
    const save = vi.spyOn(api, "saveSettings").mockResolvedValue(answer(false));
    show();
    expect(await screen.findByRole("heading", question)).toBeVisible();
    fireEvent.change(screen.getByLabelText("Model"), {
      target: { value: "0" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Use this model" }));
    await waitFor(() =>
      expect(screen.queryByRole("heading", question)).toBeNull(),
    );
    expect(save).toHaveBeenCalledWith({ printer_profile: one });
    expect(document.getElementById("content")).toHaveFocus();
  });

  it("can be put off", async () => {
    const save = vi
      .spyOn(api, "saveSettings")
      .mockRejectedValueOnce(new ApiError(500, "It broke."))
      .mockResolvedValue(answer(false));
    show();
    const later = await screen.findByRole("button", { name: "Later" });
    fireEvent.click(later);
    // Not kept: it is still asked.
    expect(await screen.findByText(/Something went wrong/)).toBeVisible();
    fireEvent.click(later);
    await waitFor(() =>
      expect(screen.queryByRole("heading", question)).toBeNull(),
    );
    expect(save).toHaveBeenLastCalledWith({ printer_later: true });
    expect(
      await screen.findByText("You can choose it at any time in the settings."),
    ).toBeVisible();
  });
});
