import { describe, it, expect, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { LanguageProvider } from "@/lib/i18n";
import { PrinterOffDialog } from "./PrinterOffDialog";

describe("PrinterOffDialog", () => {
  it("announces what it asks, not only why the server refused", () => {
    render(
      <LanguageProvider>
        <PrinterOffDialog
          reason="The printer does not answer."
          about="cube.ctb"
          more="Another line to know."
          confirmLabel="Delete anyway"
          onConfirm={vi.fn()}
          onCancel={vi.fn()}
        />
      </LanguageProvider>,
    );
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveAccessibleDescription(
      /The printer does not answer\..*cube\.ctb.*Another line to know\./s,
    );
    expect(dialog.getAttribute("aria-describedby")).toBeTruthy();
    expect(dialog).toHaveAccessibleDescription(/the print will be ruined/);
  });

  it("cancels on Escape, and does not confirm", () => {
    const onConfirm = vi.fn();
    const onCancel = vi.fn();
    render(
      <LanguageProvider>
        <PrinterOffDialog
          reason="The printer does not answer."
          confirmLabel="Delete anyway"
          onConfirm={onConfirm}
          onCancel={onCancel}
        />
      </LanguageProvider>,
    );
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    expect(onCancel).toHaveBeenCalledTimes(1);
    expect(onConfirm).not.toHaveBeenCalled();
  });

  it("keeps the warning in the colour of the text, not the grey of a reason", () => {
    render(
      <LanguageProvider>
        <PrinterOffDialog
          reason="The printer does not answer."
          confirmLabel="Delete anyway"
          onConfirm={vi.fn()}
          onCancel={vi.fn()}
        />
      </LanguageProvider>,
    );
    const dialog = screen.getByRole("dialog");
    const described = document.getElementById(
      dialog.getAttribute("aria-describedby") ?? "",
    );
    // One colour only on what holds the lines: two classes would leave
    // the choice to the order of the style sheet.
    expect(described).toHaveClass("text-foreground");
    expect(described).not.toHaveClass("text-muted-foreground");
    expect(screen.getByText("The printer does not answer.")).toHaveClass(
      "text-muted-foreground",
    );
  });
});
