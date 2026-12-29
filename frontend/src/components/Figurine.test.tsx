import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Figurine } from "@/components/Figurine";

const drawn = (reached?: number) =>
  render(<Figurine reached={reached} />).container.firstElementChild!;

describe("Figurine", () => {
  it("is for the look of it alone", () => {
    expect(drawn()).toHaveAttribute("aria-hidden", "true");
    expect(drawn()).toHaveTextContent("");
  });

  it("is whole, with its pearl, unless it is being printed", () => {
    const whole = drawn();
    expect(whole.querySelector("[data-pearl]")).toHaveClass("figurine-pearl");
    expect(whole.querySelector(".piece-left")).toBeNull();
  });

  it("goes up from its foot, and has its pearl once it is over", () => {
    const half = drawn(0.25);
    expect(half.querySelector("[data-reached]")).toHaveStyle({
      clipPath: "inset(75.0% 0 0 0)",
    });
    expect(half.querySelector(".piece-left")).not.toBeNull();
    expect(half.querySelector("[data-pearl]")).toHaveClass("figurine-ring");
    expect(drawn(1).querySelector("[data-pearl]")).toHaveClass(
      "figurine-pearl",
    );
  });

  it("stays within its ends, whatever the printer says", () => {
    expect(drawn(-1).querySelector("[data-reached]")).toHaveStyle({
      clipPath: "inset(100.0% 0 0 0)",
    });
    expect(drawn(7).querySelector(".piece-left")).toBeNull();
  });
});
