import { describe, it, expect } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { PrintProgress } from "./PrintProgress";
import type { PrintJob } from "./PrintProgress";
import { formatClock } from "@/lib/i18n";

const mockJob: PrintJob = {
  fileName: "dragon.ctb",
  currentLayer: 847,
  totalLayers: 2140,
  progress: 39.6,
  elapsedTime: 4820,
  remainingTime: 7340,
  status: "printing",
};

describe("PrintProgress", () => {
  it("shows how far it is in one large figure, never ahead of itself", () => {
    const { container, rerender } = render(<PrintProgress job={mockJob} />);
    const figure = () => container.querySelector(".figures")!;
    expect(figure()).toHaveTextContent(/^39%$/);
    // The bar says it to a screen reader, once.
    expect(figure()).toHaveAttribute("aria-hidden", "true");
    rerender(<PrintProgress job={{ ...mockJob, progress: 99.9 }} />);
    expect(figure()).toHaveTextContent(/^99%$/);
  });

  it("shows the object as far as it is printed, or nothing", () => {
    const { container } = render(<PrintProgress job={mockJob} />);
    const picture = container.querySelector("img")!;
    expect(picture.src).toContain("dragon.ctb");
    expect(picture).toHaveAttribute("alt", "");
    fireEvent.error(picture);
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("[data-pearl]")).not.toBeNull();
    expect(screen.getByRole("progressbar")).toBeInTheDocument();
  });

  it("puts the figurine where there is no picture, as far as it is printed", () => {
    const { container, rerender } = render(<PrintProgress job={mockJob} />);
    const figurine = () => container.querySelector("[data-reached]");
    expect(container.querySelector("[data-pearl]")).toBeNull();
    rerender(<PrintProgress job={{ ...mockJob, fileName: "" }} />);
    expect(figurine()).toHaveStyle({ clipPath: "inset(60.4% 0 0 0)" });
    rerender(
      <PrintProgress
        job={{ ...mockJob, fileName: "", progressUnknown: true }}
      />,
    );
    expect(figurine()).toBeNull();
  });

  it("puts the figures under the object where the letters are too large", () => {
    const { container } = render(<PrintProgress job={mockJob} />);
    // The least each needs, counted in letters: the row breaks by itself.
    expect(container.firstChild).toHaveClass("flex", "flex-wrap");
    expect(container.querySelector(".figures")!.parentElement).toHaveClass(
      "min-w-[min(100%,9rem)]",
      "flex-[5_1_0%]",
    );
  });

  it("says which layer it is at", () => {
    render(<PrintProgress job={mockJob} />);
    expect(screen.getByText("Layer 847 of 2,140")).toBeInTheDocument();
  });

  it("renders elapsed time", () => {
    render(<PrintProgress job={mockJob} />);
    expect(screen.getByText(/Running for 1h 20m/)).toBeInTheDocument();
  });

  it("renders remaining time", () => {
    render(<PrintProgress job={mockJob} />);
    expect(screen.getByText("2h 2m left")).toBeInTheDocument();
  });

  it("renders file name", () => {
    render(<PrintProgress job={mockJob} />);
    expect(screen.getByText("dragon.ctb")).toBeInTheDocument();
  });

  it("names its bar, and says how far it is", () => {
    render(<PrintProgress job={mockJob} />);
    const bar = screen.getByRole("progressbar", { name: "Print progress" });
    expect(bar).toHaveAttribute("aria-valuenow", "39.6");
    expect(bar).toHaveAttribute("aria-valuetext", "39.6%");
  });

  it("says that its times are estimates", () => {
    // Both come from the same percentage: neither is measured.
    render(<PrintProgress job={mockJob} />);
    expect(screen.getByText(/1h 20m/)).toHaveTextContent("estimate");
  });

  it("says what the file name shown is the name of", () => {
    render(<PrintProgress job={mockJob} />);
    expect(screen.getByText("File being printed")).toBeInTheDocument();
  });

  it("shows the expected end time and where it comes from", () => {
    const endsAt = Math.floor(Date.now() / 1000) + 3600;
    render(
      <PrintProgress
        job={{ ...mockJob, endsAt, timeLeftSource: "observed" }}
      />,
    );
    expect(
      screen.getByText(new RegExp(formatClock("en", endsAt))),
    ).toBeInTheDocument();
    expect(screen.getAllByText(/2h 2m/)).toHaveLength(1);
    expect(screen.getByText(/from the pace so far/)).toBeInTheDocument();
  });

  it("shows no end time when none is given", () => {
    render(<PrintProgress job={mockJob} />);
    expect(screen.queryByText(/from the pace so far/)).toBeNull();
    expect(
      screen.queryByText(
        (_, element) =>
          element?.tagName === "P" &&
          /Ends around/.test(element.textContent ?? ""),
      ),
    ).toBeNull();
  });

  it("keeps its bar within its ends whatever figure it is given", () => {
    // Out of them, the bar would say nothing at all of how far it is.
    const { rerender } = render(
      <PrintProgress job={{ ...mockJob, progress: 100.4 }} />,
    );
    const bar = screen.getByRole("progressbar");
    expect(bar).toHaveAttribute("aria-valuenow", "100");
    rerender(<PrintProgress job={{ ...mockJob, progress: -0.9 }} />);
    expect(bar).toHaveAttribute("aria-valuenow", "0");
  });
});
