import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { More } from "@/components/More";

describe("More", () => {
  it("is three dots, whose name can be read and heard", () => {
    render(<More label="More actions">what it holds</More>);
    const button = screen.getByRole("button", { name: "More actions" });
    expect(button).toHaveTextContent("");
    expect(button).toHaveAttribute("title", "More actions");
    fireEvent.click(button);
    expect(
      screen.getByRole("dialog", { name: "More actions" }),
    ).toHaveTextContent("what it holds");
  });

  it("says in words what is being done of it", () => {
    render(
      <More label="More actions" busy="Deleting…">
        what it holds
      </More>,
    );
    const button = screen.getByRole("button", { name: "Deleting…" });
    expect(button).toHaveTextContent("Deleting…");
    expect(button).not.toHaveAttribute("title");
  });
});
