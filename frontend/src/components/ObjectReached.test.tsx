import { describe, expect, it } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { ObjectReached } from "./ObjectReached";

describe("the object of a print", () => {
  it.each([
    [0.4, "0.600"],
    // More layers than the file says, or fewer than none.
    [1.7, "0.000"],
    [-1, "1.000"],
  ])("is lit from its foot up to where the print is: %d", (done, above) => {
    const { container } = render(
      <ObjectReached url="/a" done={done} alt="A bust" onMissing={() => {}} />,
    );
    fireEvent.load(screen.getByRole("img", { name: "A bust" }));
    expect(container.querySelector("[data-reached]")).toHaveAttribute(
      "data-reached",
      above,
    );
  });
});
