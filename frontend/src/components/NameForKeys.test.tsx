import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { CommandForName, NameForKeys } from "@/components/NameForKeys";
import { Toaster } from "@/components/ui/sonner";
import type { PublicName } from "@/lib/api";
import { LanguageProvider } from "@/lib/i18n";

const DAY = 86400;
const ready: PublicName = {
  name: "printer.example.org",
  at_home: "https://printer.example.org:5443",
  leads: "here",
  this_computer: "192.168.1.20",
  certificate: "trusted",
  certificate_ends: Date.now() / 1000 + 60 * DAY,
};

const show = (state?: Partial<PublicName>, here = false) =>
  render(
    <LanguageProvider>
      <Toaster />
      {state ? (
        <NameForKeys state={{ ...ready, ...state }} here={here} />
      ) : (
        <CommandForName />
      )}
    </LanguageProvider>,
  );
const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
const command = () => document.querySelector("code")?.textContent;

describe("NameForKeys", () => {
  it("makes the command, once the name is one", () => {
    show();
    expect(command()).toBeUndefined();
    type("Name for Meepearl", " Printer.Example.org ");
    expect(command()).toBe(
      "sudo mariner3d-setup-pi --only certificate --domain printer.example.org --add-backports",
    );
    type("Where its DNS is kept", "ovh");
    expect(command()).toMatch(
      /--domain printer.example.org --dns-provider ovh /,
    );
  });

  it("puts nothing in a command but a name and a word", () => {
    show();
    for (const wrong of [
      "a.org; reboot",
      "$(reboot).org",
      "a.org --undo",
      "-a.org",
      "192.168.1.20",
      "printer",
    ]) {
      type("Name for Meepearl", wrong);
      expect(command(), wrong).toBeUndefined();
    }
    expect(screen.getByLabelText("Name for Meepearl")).toBeInvalid();
    type("Name for Meepearl", "a.example.org");
    for (const wrong of ["ovh --undo", "ovh;ls", ""]) {
      type("Where its DNS is kept", wrong);
      expect(command(), wrong).toBeUndefined();
    }
  });

  it("copies the command, or says that it could not", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    show();
    type("Name for Meepearl", "a.example.org");
    const button = screen.getByRole("button", { name: "Copy the command" });
    fireEvent.click(button);
    await waitFor(() => expect(screen.getByText("Copied.")).toBeVisible());
    expect(writeText).toHaveBeenCalledWith(command());
    writeText.mockRejectedValue(new Error());
    fireEvent.click(button);
    // On a busy computer the message is there a moment before it is seen.
    await waitFor(() =>
      expect(screen.getByText(/did not let it be copied/)).toBeVisible(),
    );
    // Ready for the keys that copy.
    expect(getSelection()?.toString()).toBe(command());
    vi.unstubAllGlobals();
  });

  it("says that all is ready", () => {
    show({});
    const list = screen.getByRole("list", { name: "What is ready" });
    expect(
      screen.getByRole("heading", { name: "What is ready" }),
    ).toBeVisible();
    expect(list).toHaveTextContent(/accepted by browsers, until/);
    expect(list).toHaveTextContent("printer.example.org leads to Meepearl.");
    expect(screen.queryByRole("textbox")).toBeNull();
  });

  it("speaks only of what is wrong where the page is open at the name", () => {
    const { container } = show({ leads: "nowhere" }, true);
    expect(container.querySelector("ul:not([data-sonner-toaster])")).toBeNull();
    cleanup();
    show({ certificate: "untrusted", certificate_ends: null }, true);
    expect(screen.getAllByRole("listitem")).toHaveLength(1);
    expect(screen.getByRole("listitem")).toHaveTextContent(
      /not one that browsers accept for printer.example.org/,
    );
    expect(screen.getByLabelText("Name for Meepearl")).toHaveValue(
      "printer.example.org",
    );
  });

  it("says what to do of a name that does not lead here", async () => {
    for (const [leads, words] of [
      ["nowhere", /leads nowhere yet.*lead to 192.168.1.20/],
      ["elsewhere", /leads elsewhere.*lead to 192.168.1.20/],
      [null, /could not be found out/],
    ] as const) {
      show({ leads });
      expect(await screen.findByText(words)).toBeVisible();
      cleanup();
    }
  });

  it("gives the command again for a certificate that will not do", async () => {
    for (const state of [
      { certificate: "untrusted", certificate_ends: null },
      { certificate_ends: Date.now() / 1000 + 5 * DAY },
    ] as const) {
      show(state);
      // Not supposed to be the usual one: it would be asked for its login.
      expect(command()).toBeUndefined();
      type("Where its DNS is kept", "ovh");
      expect(command()).toMatch(
        /--domain printer.example.org --dns-provider ovh /,
      );
      cleanup();
    }
    show({ certificate: "unreachable", certificate_ends: null });
    expect(await screen.findByText(/could not be looked at/)).toBeVisible();
    expect(command()).toBeUndefined();
  });
});
