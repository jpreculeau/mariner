import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it } from "vitest";
import { helpHere } from "@/lib/help";
import { testPieces } from "@/lib/test-pieces";
import TestPieces from "./TestPieces";

describe("the page of the test pieces", () => {
  beforeEach(() => {
    render(
      <MemoryRouter>
        <TestPieces />
      </MemoryRouter>,
    );
  });

  it("gives the one that it holds, and says whose it is", () => {
    const rook = screen.getByRole("region", { name: "The Meepearl rook" });
    const get = within(rook).getByRole("link", {
      name: "Download the 3D file",
    });
    expect(get).toHaveAttribute("download");
    expect(get).toHaveAttribute("href", "/test-pieces/meepearl-rook.stl");
    // What its licence asks for: whose it was, and what was changed.
    expect(rook).toHaveTextContent(
      "Made from the rook of Brad Hill for his printer LittleRP (2014), then for Make: magazine (2015): our name in place of theirs, and a pearl on top.",
    );
    for (const [name, thing] of [
      ["The rook of LittleRP", "399545"],
      ["The one of Make:", "533652"],
    ]) {
      expect(within(rook).getByRole("link", { name })).toHaveAttribute(
        "href",
        `https://www.thingiverse.com/thing:${thing}`,
      );
    }
    expect(
      within(rook).getByRole("link", { name: "Licence CC BY-SA" }),
    ).toHaveAttribute(
      "href",
      expect.stringContaining("creativecommons.org/licenses/by-sa/"),
    );
    // Meepearl slices nothing.
    expect(rook).toHaveTextContent("Slice it with your slicer");
  });

  it("sends to the site of who makes each of the others", () => {
    const others = screen.getByRole("region", { name: "To set the exposure" });
    for (const { name, maker, site } of testPieces) {
      const link = within(others).getByRole("link", { name });
      expect(link).toHaveAttribute("href", site);
      expect(link).toHaveAttribute("rel", "noreferrer");
      expect(site).toMatch(/^https:/);
      expect(link.closest("li")).toHaveTextContent(maker);
    }
  });

  it("leads back to the files, and has its place in the guide", () => {
    expect(screen.getByRole("link", { name: "Files" })).toHaveAttribute(
      "href",
      "/files",
    );
    expect(helpHere("/files/test-pieces")).toEqual([
      "screens.help-test-pieces",
    ]);
  });
});
