import { describe, it, expect, vi } from "vitest";
import { toast as sonner } from "sonner";

vi.mock("sonner", () => ({ toast: { dismiss: vi.fn() } }));
import { readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { useState } from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogTitle,
} from "./dialog";

function Opened({ removeOpener = false }: { removeOpener?: boolean }) {
  const [open, setOpen] = useState(false);
  const [gone, setGone] = useState(false);
  return (
    <>
      <main id="content" tabIndex={-1}>
        {!gone && (
          <button
            onClick={() => {
              setOpen(true);
              if (removeOpener) setTimeout(() => setGone(true));
            }}
          >
            open
          </button>
        )}
      </main>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogTitle>Question</DialogTitle>
          <DialogDescription>Text</DialogDescription>
          {/* As the field of a new folder does: it takes focus the
              moment it is shown. */}
          <input autoFocus aria-label="name" />
          <button onClick={() => setOpen(false)}>shut</button>
        </DialogContent>
      </Dialog>
    </>
  );
}

describe("Dialog", () => {
  it("gives focus back to what opened it", async () => {
    // Opened by the page, not by a trigger of its own: left alone, focus
    // would fall to the top of the page.
    render(<Opened />);
    const opener = screen.getByRole("button", { name: "open" });
    opener.focus();
    fireEvent.click(opener);
    fireEvent.click(await screen.findByRole("button", { name: "shut" }));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(opener).toHaveFocus());
  });

  it("gives focus to the content when what opened it is gone", async () => {
    render(<Opened removeOpener />);
    const opener = screen.getByRole("button", { name: "open" });
    opener.focus();
    fireEvent.click(opener);
    fireEvent.click(await screen.findByRole("button", { name: "shut" }));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(screen.getByRole("main")).toHaveFocus());
  });

  it("names its button to close in the page's language", async () => {
    render(<Opened />);
    fireEvent.click(screen.getByRole("button", { name: "open" }));
    expect(
      await screen.findByRole("button", { name: "Close" }),
    ).toBeInTheDocument();
  });

  it("stays open when a message shown above it is dismissed", async () => {
    // A message says why something was refused: closing it must not also
    // close what the reader was doing.
    render(
      <>
        <Opened />
        <ol data-sonner-toaster>
          <li>
            <button>dismiss</button>
          </li>
        </ol>
        <button>elsewhere</button>
      </>,
    );
    fireEvent.click(screen.getByText("open"));
    await screen.findByRole("dialog");
    // The dialog starts listening a moment after it is shown.
    await new Promise((resolve) => setTimeout(resolve, 20));

    fireEvent.pointerDown(screen.getByText("dismiss"));
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(screen.queryByRole("dialog")).toBeInTheDocument();

    // Anywhere else still closes it.
    fireEvent.pointerDown(screen.getByText("elsewhere"));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("breaks a long name rather than run off the screen", async () => {
    // A file name has no space to break at: on a phone it pushed the
    // question, and its buttons, past the edge.
    render(<Opened />);
    fireEvent.click(screen.getByText("open"));
    await screen.findByRole("dialog");
    expect(screen.getByText("Question").className).toContain(
      "[overflow-wrap:anywhere]",
    );
    expect(screen.getByText("Text").className).toContain(
      "[overflow-wrap:anywhere]",
    );
  });

  it("closes a message shown above it on Escape, before itself", async () => {
    // The keyboard cannot reach the message while the dialog holds
    // focus, and the message can cover the dialog's buttons.
    const message = document.createElement("ol");
    message.setAttribute("data-sonner-toaster", "");
    message.innerHTML = "<li data-sonner-toast>refused</li>";
    document.body.appendChild(message);
    vi.mocked(sonner.dismiss).mockImplementation(() => {
      message.innerHTML = "";
      return "";
    });
    try {
      render(<Opened />);
      fireEvent.click(screen.getByText("open"));
      const dialog = await screen.findByRole("dialog");

      fireEvent.keyDown(dialog, { key: "Escape" });
      expect(sonner.dismiss).toHaveBeenCalledTimes(1);
      expect(screen.queryByRole("dialog")).toBeInTheDocument();

      fireEvent.keyDown(dialog, { key: "Escape" });
      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
      expect(sonner.dismiss).toHaveBeenCalledTimes(1);
    } finally {
      message.remove();
    }
  });

  it("closes on Escape when the message above it is already going", async () => {
    // It stays a moment as it fades: a quick second Escape was lost.
    const message = document.createElement("ol");
    message.innerHTML = '<li data-sonner-toast data-removed="true">x</li>';
    document.body.appendChild(message);
    vi.mocked(sonner.dismiss).mockClear();
    try {
      render(<Opened />);
      fireEvent.click(screen.getByText("open"));
      const dialog = await screen.findByRole("dialog");

      fireEvent.keyDown(dialog, { key: "Escape" });

      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
      expect(sonner.dismiss).not.toHaveBeenCalled();
    } finally {
      message.remove();
    }
  });
});

describe("the buttons of a question", () => {
  const SRC = resolve(__dirname, "../..");
  const footers = readdirSync(SRC, { recursive: true, encoding: "utf-8" })
    .filter((path) => /(?<!\.test)\.tsx$/.test(path))
    .flatMap((path) =>
      [
        ...readFileSync(join(SRC, path), "utf-8").matchAll(
          /<DialogFooter([^>]*)>([^]*?)<\/DialogFooter>/g,
        ),
      ].map(([, given, buttons]) => ({ path, given, buttons })),
    )
    // The foot of a file's page asks nothing.
    .filter(({ given }) => !given.includes("sticky"));

  it("stand in one order, the way out at the bottom on a phone", () => {
    render(<DialogFooter data-testid="foot" />);
    expect(screen.getByTestId("foot")).toHaveClass(
      "flex-col-reverse",
      "gap-2",
      "sm:flex-row",
    );
    expect(footers.length).toBeGreaterThan(9);
    for (const { path, given } of footers) {
      expect(given, path).not.toMatch(/gap-|flex-col/);
    }
  });

  it("all look like buttons, the way out first", () => {
    for (const { path, buttons } of footers) {
      const [first] = buttons.split("</Button>");
      expect(first, path).toContain('variant="secondary"');
      expect(buttons, path).not.toContain('variant="ghost"');
    }
  });
});
