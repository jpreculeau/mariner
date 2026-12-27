import { describe, it, expect, beforeEach } from "vitest";
import { act, render, screen, fireEvent, within } from "@testing-library/react";
import { ThemeSwitcher } from "./ThemeSwitcher";
import { themeForPrinter } from "@/lib/themes";
import { LanguageProvider } from "@/lib/i18n";

const saturn = {
  brand: "ELEGOO",
  model: "Saturn S",
  resolution: "4098x2560",
  xyz_size: "196.704x122.88x210",
};

describe("ThemeSwitcher", () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.style.cssText = "";
  });

  it("lets the reader choose the typeface", async () => {
    render(<ThemeSwitcher />);
    fireEvent.click(screen.getByRole("button", { name: "Appearance" }));

    const dyslexic = await screen.findByRole("button", {
      name: /OpenDyslexic/,
    });
    const legible = screen.getByRole("button", {
      name: /Atkinson Hyperlegible/,
    });
    expect(legible).toHaveAttribute("aria-pressed", "true");
    expect(dyslexic).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(dyslexic);

    expect(dyslexic).toHaveAttribute("aria-pressed", "true");
    expect(legible).toHaveAttribute("aria-pressed", "false");
    expect(
      document.documentElement.style.getPropertyValue("--font-body"),
    ).toContain("OpenDyslexic");
    expect(localStorage.getItem("mariner-font")).toBe("opendyslexic");
  });

  it("shows each typeface in its own letters", async () => {
    render(<ThemeSwitcher />);
    fireEvent.click(screen.getByRole("button", { name: "Appearance" }));
    const dyslexic = await screen.findByRole("button", {
      name: /OpenDyslexic/,
    });
    expect(dyslexic.style.fontFamily).toContain("OpenDyslexic");
  });

  it("still lets the colours be chosen, and says which are", async () => {
    render(<ThemeSwitcher />);
    fireEvent.click(screen.getByRole("button", { name: "Appearance" }));
    const saturn = await screen.findByRole("button", {
      name: /Elegoo Saturn/,
    });
    fireEvent.click(saturn);
    expect(saturn).toHaveAttribute("aria-pressed", "true");
    expect(localStorage.getItem("mariner-theme")).toBe("saturn");
  });

  it("follows the printer, until another is chosen", async () => {
    render(<ThemeSwitcher />);
    act(() => themeForPrinter(saturn));
    fireEvent.click(screen.getByRole("button", { name: "Appearance" }));
    const button = (name: string) => screen.findByRole("button", { name });
    expect(await button("Elegoo Saturn")).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    // Even the one the page starts with is a choice, once it is made.
    fireEvent.click(await button("ChiTu Cyan"));
    act(() => themeForPrinter(saturn));
    expect(await button("ChiTu Cyan")).toHaveAttribute("aria-pressed", "true");
  });

  it("lets the reader choose the language, each under its own name", async () => {
    render(
      <LanguageProvider>
        <ThemeSwitcher />
      </LanguageProvider>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Appearance" }));
    const french = await screen.findByRole("button", { name: "Français" });
    expect(french).toHaveAttribute("lang", "fr");
    expect(screen.getByRole("button", { name: "English" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );

    fireEvent.click(french);

    expect(french).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("Langue")).toBeInTheDocument();
    expect(
      screen.getByText("Des lettres dessinées pour ne pas se confondre"),
    ).toBeInTheDocument();
    expect(localStorage.getItem("mariner-language")).toBe("fr");
  });

  it("is a named place, with its choices in named groups", async () => {
    render(<ThemeSwitcher />);
    fireEvent.click(screen.getByRole("button", { name: "Appearance" }));
    expect(
      await screen.findByRole("dialog", { name: "Appearance" }),
    ).toBeInTheDocument();
    for (const [group, choice] of [
      ["Printer theme", "Elegoo Saturn"],
      ["Typeface", "OpenDyslexic"],
      ["Language", "Français"],
    ]) {
      const named = screen.getByRole("group", { name: group });
      expect(
        within(named).getByRole("button", { name: new RegExp(choice) }),
      ).toBeInTheDocument();
    }
  });

  it("marks the choice made other than by a shade of grey", async () => {
    render(<ThemeSwitcher />);
    fireEvent.click(screen.getByRole("button", { name: "Appearance" }));
    const chosen = await screen.findByRole("button", {
      name: /Atkinson Hyperlegible/,
    });
    const other = screen.getByRole("button", { name: /OpenDyslexic/ });
    expect(chosen.querySelector("[data-chosen]")).not.toBeNull();
    expect(other.querySelector("[data-chosen]")).toBeNull();
  });
});
