import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter } from "react-router";
import { Help, HelpButton } from "./Help";
import { ErrorLine } from "./WhatToDo";
import { ApiError } from "@/lib/api";
import { helpForError } from "@/lib/help";

const contents = [
  {
    page: "screens",
    sections: [
      { ids: ["tour"], title: "A tour", words: "Every screen." },
      { ids: ["help-files"], title: "The files", words: "What was sent." },
      { ids: ["help-history"], title: "The history", words: "What ended." },
    ],
  },
  {
    page: "errors",
    sections: [{ ids: ["errors"], title: "What went wrong", words: "Words." }],
  },
];

const errors =
  '<main data-guide="errors"><h1>What went wrong</h1><p id="error-upload_not_stored">Make room, see <a href="screens.html#help-files">the files</a>.</p></main>';
const screens =
  '<main data-guide="screens"><h1>A tour</h1><h2 id="help-files">The files</h2></main>';

function show(at = "/files") {
  window.history.replaceState(null, "", at);
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <BrowserRouter>
        <main id="content" tabIndex={-1}>
          <input aria-label="Being typed" />
          <HelpButton />
          <ErrorLine
            error={new ApiError(507, "No room.", "upload_not_stored")}
          />
        </main>
        <Help />
      </BrowserRouter>
    </QueryClientProvider>,
  );
}

describe("the help", () => {
  beforeEach(() => {
    Element.prototype.scrollIntoView = vi.fn();
    vi.spyOn(globalThis, "fetch").mockImplementation((what) =>
      Promise.resolve(
        new Response(
          String(what).endsWith("contents.json")
            ? JSON.stringify(contents)
            : String(what).endsWith("errors.html")
              ? errors
              : screens,
        ),
      ),
    );
  });
  afterEach(() => vi.restoreAllMocks());

  it("starts with the screen it was opened on, then has all of the guide", async () => {
    show();
    const button = screen.getByRole("button", { name: "Help on this screen" });
    button.focus();
    fireEvent.click(button);
    const help = await screen.findByRole("dialog", { name: "Help" });
    const here = await within(help).findByRole("region", {
      name: "On this screen",
    });
    expect(
      within(here)
        .getAllByRole("link")
        .map((link) => link.getAttribute("href")),
    ).toEqual(["?help=screens.help-files"]);
    expect(
      within(within(help).getByRole("region", { name: "The whole guide" }))
        .getAllByRole("link")
        .map((link) => link.textContent),
    ).toEqual(["A tour", "What went wrong"]);
  });

  it("goes back to the page as it was, whatever was read", async () => {
    show("/files?show=printed");
    const typed = screen.getByRole("textbox", { name: "Being typed" });
    fireEvent.change(typed, { target: { value: "mine" } });
    const link = screen.getByRole("link", { name: "What to do?" });
    link.focus();
    fireEvent.click(link);
    fireEvent.click(await screen.findByRole("link", { name: "the files" }));
    await screen.findByRole("heading", { name: "The files" });
    expect(window.location.search).toBe(
      "?show=printed&help=screens.help-files",
    );
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(window.location.search).toBe("?show=printed");
    expect(typed).toHaveValue("mine");
    await waitFor(() => expect(link).toHaveFocus());
  });

  it("leads from what is wrong to its line in the errors", async () => {
    show();
    fireEvent.click(screen.getByRole("link", { name: "What to do?" }));
    const line = (await screen.findByText(/Make room/)).closest("p");
    await waitFor(() => expect(line).toHaveFocus());
    expect(line).toHaveClass("guide-asked");
  });

  it("goes back to what was read before with the browser's own button", async () => {
    show();
    fireEvent.click(screen.getByRole("link", { name: "What to do?" }));
    fireEvent.click(await screen.findByRole("link", { name: "the files" }));
    await screen.findByRole("heading", { name: "The files" });
    window.history.back();
    expect(await screen.findByText(/Make room/)).toBeVisible();
  });

  it("closes where the address itself had led to it", async () => {
    show("/files?help=errors");
    await screen.findByText(/Make room/);
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(window.location.pathname + window.location.search).toBe("/files");
  });

  it("closes at once there too, whatever was read since", async () => {
    show("/files?help=errors");
    fireEvent.click(await screen.findByRole("link", { name: "the files" }));
    await screen.findByRole("heading", { name: "The files" });
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(window.location.pathname + window.location.search).toBe("/files");
  });

  it.each(["constructor", "__proto__", "nothing"])(
    "has what to read at an address that is no tab of the settings: %s",
    async (tab) => {
      show(`/settings/${tab}?help=home`);
      const here = await screen.findByRole("region", {
        name: "The whole guide",
      });
      expect(within(here).getAllByRole("link")).toHaveLength(2);
    },
  );

  it("is searched", async () => {
    show("/?help=home");
    const field = await screen.findByRole("searchbox", {
      name: "Search the help",
    });
    fireEvent.change(field, { target: { value: "sent" } });
    expect(screen.getByRole("status")).toHaveTextContent("1 place found");
    expect(screen.getByRole("link")).toHaveAttribute(
      "href",
      "?help=screens.help-files",
    );
    fireEvent.change(field, { target: { value: "dragon" } });
    expect(screen.getByRole("status")).toHaveTextContent(
      "Nothing in the guide has all of these words.",
    );
  });

  it.each(["/files?help=../api/settings", "/files?help=//example.org"])(
    "asks for nothing but a page of the guide: %s",
    async (address) => {
      show(address);
      await screen.findByRole("dialog");
      for (const [what] of vi.mocked(fetch).mock.calls) {
        expect(what).toBe("/guide/en/contents.json");
      }
    },
  );

  it("says so where there is no guide", async () => {
    vi.mocked(fetch).mockImplementation(() =>
      Promise.resolve(new Response("<!DOCTYPE html>")),
    );
    show("/?help=home");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "This is not in the guide of this installation.",
    );
  });

  it("has a place for a failure without a code of its own", () => {
    expect(helpForError(new ApiError(500, "x"))).toBe("errors.error-unknown");
    expect(helpForError(new ApiError(500, "x", "new_one"))).toBe(
      "errors.error-unknown",
    );
    expect(helpForError(new TypeError("x"))).toBe("errors.error-network");
  });
});
