import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import {
  render,
  screen,
  fireEvent,
  waitFor,
  within,
  createEvent,
} from "@testing-library/react";
import type { QueryClient } from "@tanstack/react-query";
import App from "./App";
import { themeInUse } from "@/lib/themes";
import { api, shouldRetry } from "@/lib/api";

// The clients the page makes, to look at how they are set.
const made = vi.hoisted(() => [] as QueryClient[]);
vi.mock("@tanstack/react-query", async (original) => {
  const real = await original<typeof import("@tanstack/react-query")>();
  class Recorded extends real.QueryClient {
    constructor(...args: ConstructorParameters<typeof real.QueryClient>) {
      super(...args);
      made.push(this);
    }
  }
  return { ...real, QueryClient: Recorded };
});

/** The page once Meepearl has said that it is signed in. */
async function shown() {
  const rendered = render(<App />);
  await screen.findByRole("navigation");
  return rendered;
}

describe("App", () => {
  beforeEach(() => {
    localStorage.clear();
    window.history.pushState({}, "", "/");
    vi.spyOn(api, "printStatus").mockReturnValue(new Promise(() => {}));
    vi.spyOn(api, "listFiles").mockReturnValue(new Promise(() => {}));
    // Signed in: what is shown to who is not is in Gate.test.
    vi.spyOn(api, "authState").mockResolvedValue({
      password_set: true,
      signed_in: true,
    });
  });
  afterEach(() => vi.restoreAllMocks());

  it("asks again of what it fetched by the rule of shouldRetry", async () => {
    made.length = 0;
    await shown();
    expect(made.length).toBeGreaterThan(0);
    for (const client of made) {
      expect(client.getDefaultOptions().queries?.retry).toBe(shouldRetry);
    }
  });

  it("opens the calibration from the files, and goes there", async () => {
    window.history.pushState({}, "", "/files");
    await shown();
    fireEvent.click(await screen.findByRole("link", { name: "Calibration" }));
    expect(
      await screen.findByRole("heading", { name: "Calibration" }),
    ).toBeVisible();
    expect(window.location.pathname).toBe("/files/test-pieces");
    await waitFor(() =>
      expect(document.activeElement).toBe(document.getElementById("content")),
    );
  });

  it("has them in the menu of the files too, for a phone", async () => {
    window.history.pushState({}, "", "/files");
    await shown();
    fireEvent.click(
      await screen.findByRole("button", { name: "More actions" }),
    );
    expect(
      within(screen.getByRole("dialog", { name: "More actions" })).getByRole(
        "link",
        { name: "Calibration" },
      ),
    ).toHaveAttribute("href", "/files/test-pieces");
  });

  it("keeps the page when a file is dropped beside any drop zone", async () => {
    await shown();
    const drop = (types: string[]) => {
      const event = new Event("drop", { bubbles: true, cancelable: true });
      Object.defineProperty(event, "dataTransfer", { value: { types } });
      document.body.dispatchEvent(event);
      return event;
    };
    expect(drop(["Files"]).defaultPrevented).toBe(true);
    // A text dragged into a field keeps working.
    expect(drop(["text/plain"]).defaultPrevented).toBe(false);
  });

  it("keeps the page when a file is dropped before signing in", async () => {
    // The form to sign in is a page too: a file dropped on it would be
    // opened in its place.
    vi.spyOn(api, "authState").mockResolvedValue({
      password_set: true,
      signed_in: false,
    });
    render(<App />);
    await screen.findByRole("heading", { name: "Sign in to Meepearl" });
    const event = new Event("drop", { bubbles: true, cancelable: true });
    Object.defineProperty(event, "dataTransfer", {
      value: { types: ["Files"] },
    });
    document.body.dispatchEvent(event);
    expect(event.defaultPrevented).toBe(true);
  });

  it("on the files page a file dropped beside the list is held", async () => {
    // Kept for the page whole: the browser would open it in place of Meepearl.
    vi.mocked(api.listFiles).mockResolvedValue({ directories: [], files: [] });
    const upload = vi.spyOn(api, "uploadFile").mockResolvedValue();
    window.history.pushState({}, "", "/files");
    await shown();
    await screen.findByText("This folder is empty.");
    const heading = screen.getByRole("heading", { level: 1 });
    const dragged = (types: string[]) => ({
      dataTransfer: {
        types,
        files: types.includes("Files") ? [new File(["x"], "one.ctb")] : [],
      },
    });
    const over = createEvent.dragOver(heading, dragged(["Files"]));
    fireEvent(heading, over);
    expect(over.defaultPrevented).toBe(true);
    const drop = createEvent.drop(heading, dragged(["Files"]));
    fireEvent(heading, drop);
    expect(drop.defaultPrevented).toBe(true);
    // Not sent either: it was not dropped where files are.
    expect(upload).not.toHaveBeenCalled();
    // Text dragged over the page is the browser's business.
    const text = createEvent.dragOver(heading, dragged(["text/plain"]));
    fireEvent(heading, text);
    expect(text.defaultPrevented).toBe(false);
  });

  it("opens the history of the prints at its own address", async () => {
    vi.spyOn(api, "printHistory").mockReturnValue(new Promise(() => {}));
    window.history.pushState({}, "", "/history");
    await shown();
    expect(
      await screen.findByRole("heading", { name: "Print history" }),
    ).toBeVisible();
  });

  it("lets a keyboard go straight to the content, past the menu", async () => {
    await shown();
    const skip = screen.getByRole("link", { name: "Skip to content" });
    // First of the page, so the first that Tab reaches.
    expect(document.querySelector("a, button")).toBe(skip);
    const main = screen.getByRole("main");
    expect(skip).toHaveAttribute("href", `#${main.id}`);
    // And something focus can land on.
    expect(main).toHaveAttribute("tabindex", "-1");
  });

  it("says that there is nothing at an unknown address, and the way back", async () => {
    window.history.pushState({}, "", "/nowhere");
    await shown();
    expect(
      screen.getByRole("heading", { level: 1, name: "Page not found" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Back to the home page" }),
    ).toHaveAttribute("href", "/");
    expect(document.title).toBe("Page not found · Meepearl");
  });

  it("puts focus in the content when another page is shown", async () => {
    // Else it stays on a link of the menu, or falls to the top.
    await shown();
    const files = screen.getByRole("link", { name: "Files" });
    files.focus();
    fireEvent.click(files);

    await waitFor(() => expect(screen.getByRole("main")).toHaveFocus());
    expect(document.title).toBe("Files · Meepearl");
  });

  it("leaves focus on the tab of the settings that is opened", async () => {
    vi.spyOn(api, "settings").mockResolvedValue({
      settings: {
        printer_display_name: "Saturn",
        uvtools_enabled: true,
        sdcp_enabled: true,
        assume_printer_off: false,
        adhesion_check: false,
        printer_profile: null,
      },
      restart_needed: false,
      can_restart: true,
      ask_which_printer: false,
    });
    window.history.pushState({}, "", "/settings/printer");
    await shown();
    const tab = await screen.findByRole("tab", { name: "Files" });
    tab.focus();
    fireEvent.click(tab);
    await waitFor(() => expect(tab).toHaveAttribute("aria-selected", "true"));
    expect(tab).toHaveFocus();
  });

  describe("the way to the diagnostics, from the dashboard", () => {
    const settings = {
      settings: {
        printer_display_name: "Saturn",
        uvtools_enabled: true,
        sdcp_enabled: true,
        assume_printer_off: false,
        adhesion_check: false,
        printer_profile: null,
      },
      restart_needed: false,
      can_restart: true,
      ask_which_printer: false,
    };
    const nothingYet = {
      meepearl: null,
      computer: null,
      printer: null,
      room: { files: null, spool: null },
      exchanges: [],
      problems: [],
      problems_since_start: 0,
    };
    let scrolled: Element[] = [];

    beforeEach(() => {
      scrolled = [];
      Element.prototype.scrollIntoView = function (this: Element) {
        scrolled.push(this);
      };
      vi.spyOn(api, "settings").mockResolvedValue(settings);
      vi.spyOn(api, "diagnostics").mockResolvedValue(nothingYet);
      vi.spyOn(api, "passkeys").mockResolvedValue({
        possible: false,
        usable_here: false,
        public_name: null,
        address: null,
        keys: [],
        only_from_internet: false,
        most: 10,
        name_at_most: 40,
      });
      vi.mocked(api.printStatus).mockResolvedValue({
        state: "CLOSED",
        selected_file: "",
        progress: 0,
        current_layer: 0,
        layer_count: 0,
        print_time_secs: 0,
        time_left_secs: 0,
      });
    });
    afterEach(() => {
      window.location.hash = "";
    });

    it("takes the colours of the printer, once it is known", async () => {
      vi.mocked(api.settings).mockResolvedValue({
        ...settings,
        settings: {
          ...settings.settings,
          printer_profile: {
            brand: "ELEGOO",
            model: "Saturn S",
            resolution: "4098x2560",
            xyz_size: "196.704x122.88x210",
          },
        },
      });
      render(<App />);
      await waitFor(() => expect(themeInUse().id).toBe("saturn"));
    });

    it("is read in the language chosen in its settings", async () => {
      window.history.pushState({}, "", "/settings/appearance");
      await shown();
      fireEvent.click(await screen.findByRole("button", { name: "Français" }));

      expect(
        screen.getByRole("link", { name: "Aller au contenu" }),
      ).toBeInTheDocument();
      expect(
        screen.getByRole("heading", {
          level: 1,
          name: "Réglages",
        }),
      ).toBeInTheDocument();
      expect(screen.getByText("Police de caractères")).toBeInTheDocument();
      expect(document.documentElement.lang).toBe("fr");
    });

    const followTheLink = async () => {
      fireEvent.click(
        await screen.findByRole("link", { name: "See the diagnostics" }),
      );
      const title = await screen.findByRole("heading", {
        level: 2,
        name: "Diagnostics",
      });
      // Settled: what the page does when it has been shown is done.
      await waitFor(() => expect(title).toHaveFocus());
      expect(screen.getByRole("main")).not.toHaveFocus();
      expect(scrolled).toContain(document.getElementById("diagnostics"));
    };

    it("lands on the diagnostics when the settings are not yet known", async () => {
      await shown();
      await followTheLink();
    });

    it("lands on the diagnostics when the settings are already known", async () => {
      window.history.pushState({}, "", "/settings");
      await shown();
      await screen.findByRole("tab", { name: "Upkeep" });
      fireEvent.click(screen.getByRole("link", { name: "Home" }));
      await screen.findByRole("heading", { name: "Printer not answering" });
      scrolled = [];

      await followTheLink();
    });
  });

  it("does not take focus when the page is first shown", async () => {
    await shown();
    expect(screen.getByRole("main")).not.toHaveFocus();
  });

  it("has one place for its messages", async () => {
    await shown();
    expect(screen.getAllByRole("region")).toHaveLength(1);
  });

  it("goes on showing an upload on whichever page is shown", async () => {
    // The file goes on being sent when the reader looks at the printer.
    vi.mocked(api.listFiles).mockResolvedValue({ directories: [], files: [] });
    vi.spyOn(api, "uploadFile").mockReturnValue(new Promise(() => {}));
    window.history.pushState({}, "", "/files");
    const { container } = await shown();
    await screen.findByText("This folder is empty.");
    fireEvent.change(
      container.querySelector('input[type="file"]') as HTMLInputElement,
      { target: { files: [new File(["x"], "dragon.ctb")] } },
    );
    await screen.findByRole("progressbar", { name: "Upload progress" });

    fireEvent.click(screen.getByRole("link", { name: "Home" }));

    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "Home",
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("progressbar", { name: "Upload progress" }),
    ).toBeInTheDocument();

    // And no second file is taken meanwhile, back on the files.
    fireEvent.click(screen.getByRole("link", { name: "Files" }));
    expect(
      await screen.findByRole("button", { name: "Upload a file" }),
    ).toHaveAttribute("aria-disabled", "true");
  });
});
