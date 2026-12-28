import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { ObjectReached } from "./ObjectReached";
import * as extent from "@/lib/extent";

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

describe("an object told from its ground", () => {
  const looked = (cut: string | null) =>
    vi
      .spyOn(extent, "lookAt")
      .mockReturnValue({ extent: { top: 0.1, bottom: 0.9 }, cut });
  const draw = (url: string, done: number) =>
    render(
      <ObjectReached url={url} done={done} alt="A bust" onMissing={() => {}} />,
    );

  it("is in the colours of the theme, over the shape of what is left", () => {
    looked("data:image/png;base64,AA");
    const { container } = draw("/b?v=1", 0.5);
    fireEvent.load(screen.getByRole("img", { name: "A bust" }));
    expect(container.querySelector("[data-reached]")).toHaveAttribute(
      "data-reached",
      "0.500",
    );
    expect(container.querySelectorAll(".piece")).toHaveLength(2);
    expect(container.querySelectorAll(".piece-left")).toHaveLength(1);
    expect(screen.getByRole("img", { name: "A bust" })).toBeInTheDocument();
  });

  it("is made once for a file, and again where it may be another", () => {
    const look = looked("data:image/png;base64,AA");
    for (const [url, times] of [
      ["/c?v=7", 1],
      ["/d?v=0", 2],
    ] as const) {
      look.mockClear();
      for (const _ of [1, 2]) {
        const { unmount } = draw(url, 1);
        fireEvent.load(screen.getByRole("img", { name: "A bust" }));
        unmount();
      }
      expect(look, url).toHaveBeenCalledTimes(times);
    }
  });

  it("keeps its own colours where its ground cannot be told", () => {
    looked(null);
    const { container } = draw("/e?v=1", 1);
    fireEvent.load(screen.getByRole("img", { name: "A bust" }));
    expect(container.querySelector(".piece")).toBeNull();
  });
});
