import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { Appearance } from "./Appearance";
import { StandIn } from "./StandIn";
import { chooseStandIn, standInChosen } from "@/lib/stand-in";
import { LanguageProvider } from "@/lib/i18n";
import { themes } from "@/lib/themes";

it("shows what each theme looks like in a dot of its colours", () => {
  render(
    <LanguageProvider>
      <Appearance />
    </LanguageProvider>,
  );
  const dots = document.querySelectorAll("button span.rounded-full[style]");
  expect(dots).toHaveLength(themes.length);
  for (const [at, dot] of dots.entries()) {
    // Anything else than colours, and the browser leaves the dot empty.
    const { background } = (dot as HTMLElement).style;
    const colours = background.match(/rgb\([\d, ]+\)|#[0-9a-f]{3,6}\b/gi);
    expect(colours?.length, themes[at].id).toBeGreaterThan(1);
    expect(background, themes[at].id).not.toContain("object");
  }
});

it("marks the choice made as everywhere else, its words readable on it", () => {
  render(
    <LanguageProvider>
      <Appearance />
    </LanguageProvider>,
  );
  for (const choice of screen.getAllByRole("button")) {
    const made = choice.getAttribute("aria-pressed") === "true";
    expect(choice.classList.contains("chosen")).toBe(made);
    expect(choice.querySelector("[data-chosen]") !== null).toBe(made);
    // A grey is not read on every colour a choice made is filled with.
    if (made) expect(choice.innerHTML).not.toContain("text-muted-foreground");
  }
});

it("chooses what stands for a file without a picture, shown as it is", () => {
  localStorage.clear();
  render(
    <LanguageProvider>
      <Appearance />
      <StandIn />
    </LanguageProvider>,
  );
  const tower = screen.getByRole("button", { name: "Tower" });
  const figurine = screen.getByRole("button", { name: "Figurine of Meepearl" });
  const elsewhere = () =>
    [...document.querySelectorAll("[data-tower]")].filter(
      (one) => !one.closest("button"),
    );
  expect(tower).toHaveAttribute("aria-pressed", "true");
  expect(elsewhere()).toHaveLength(1);
  fireEvent.click(figurine);
  expect(figurine).toHaveAttribute("aria-pressed", "true");
  expect(elsewhere()).toHaveLength(0);
  expect(localStorage.getItem("meepearl-stand-in")).toBe("figurine");
  fireEvent.click(tower);
  expect(elsewhere()).toHaveLength(1);
});

it("keeps that choice for the visit in a browser that keeps nothing", () => {
  const refused = () => {
    throw new Error("refused");
  };
  vi.spyOn(Storage.prototype, "getItem").mockImplementation(refused);
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(refused);
  chooseStandIn("figurine");
  expect(standInChosen()).toBe("figurine");
  chooseStandIn("tower");
  expect(standInChosen()).toBe("tower");
  vi.restoreAllMocks();
});
