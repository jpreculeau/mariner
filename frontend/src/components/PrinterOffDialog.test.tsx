import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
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
});
