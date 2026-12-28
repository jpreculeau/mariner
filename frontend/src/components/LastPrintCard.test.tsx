import { describe, it, expect, vi } from "vitest";
import { fireEvent, render as draw, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { LastPrintCard } from "./LastPrintCard";
import type { LastPrint } from "@/lib/api";

const render = (what: JSX.Element) =>
  draw(what, {
    wrapper: ({ children }) => (
      <QueryClientProvider client={new QueryClient()}>
        {children}
      </QueryClientProvider>
    ),
  });

const completed: LastPrint = {
  filename: "dragon.ctb",
  outcome: "completed",
  begin_time: 1_700_000_000,
  end_time: 1_700_003_600,
  duration_secs: 3600,
  layers_printed: 2140,
  layer_count: 2140,
  resin_volume_ml: 42.5,
  resin_weight_g: 51,
  resin_cost: 1.8,
  resin_currency: "EUR",
  temperature: null,
  timelapse: null,
  file_gone: false,
};

describe("LastPrintCard", () => {
  it("shows the file, the outcome and how long it took", () => {
    render(<LastPrintCard print={completed} />);
    expect(screen.getByText("dragon.ctb")).toBeInTheDocument();
    // With when it ended: it may be weeks ago.
    expect(screen.getByText(/^Completed · .*2023/)).toBeInTheDocument();
    expect(screen.getByText("1h 0m")).toBeInTheDocument();
  });

  it("offers to print it again when it has just ended", () => {
    const again = vi.fn();
    const { rerender } = render(
      <LastPrintCard print={completed} onAgain={again} />,
    );
    expect(screen.getByText("Print completed")).toBeInTheDocument();
    expect(screen.getByText(/^Ended at/)).toBeInTheDocument();
    const button = screen.getByRole("button", { name: "Print again" });
    // Before the figures: on a phone it is in sight without scrolling.
    expect(
      button.compareDocumentPosition(screen.getByText("Duration")) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    fireEvent.click(button);
    expect(again.mock.lastCall?.[0].path).toBe("dragon.ctb");
    rerender(
      <LastPrintCard
        print={{ ...completed, file_gone: true }}
        onAgain={again}
      />,
    );
    expect(screen.queryByText("Print again")).toBeNull();
  });

  it("shows the layers printed over the total", () => {
    render(<LastPrintCard print={completed} />);
    expect(screen.getByText("2,140 / 2,140")).toBeInTheDocument();
  });

  it("shows the cost in the currency it was given", () => {
    render(<LastPrintCard print={completed} />);
    const cost = screen.getByText(/€/);
    expect(cost.textContent).toContain("1.80");
  });

  it("names the resin, where that was said", () => {
    const { rerender } = render(<LastPrintCard print={completed} />);
    expect(screen.queryByText("Aqua")).toBeNull();
    rerender(<LastPrintCard print={{ ...completed, resin_name: "Aqua" }} />);
    expect(screen.getByText("Aqua")).toBeInTheDocument();
  });

  it("says how warm it was, where that was noted", () => {
    const { rerender } = render(<LastPrintCard print={completed} />);
    expect(screen.queryByText("Temperature")).toBeNull();
    const warm = { low: 20.5, high: 24, unit: "°C" };
    rerender(<LastPrintCard print={{ ...completed, temperature: warm }} />);
    expect(screen.getByText("20.5 to 24.0 °C")).toBeInTheDocument();
    rerender(
      <LastPrintCard
        print={{ ...completed, temperature: { ...warm, low: 24 } }}
      />,
    );
    expect(screen.getByText("24.0 °C")).toBeInTheDocument();
  });

  it("gives no figure of a print whose outcome is not known", () => {
    render(
      <LastPrintCard
        print={{
          ...completed,
          outcome: "unknown",
          layers_printed: 12,
          duration_secs: null,
          resin_volume_ml: null,
          resin_weight_g: null,
          resin_cost: null,
          resin_currency: null,
        }}
      />,
    );
    expect(screen.getByText(/^Outcome unknown · /)).toBeInTheDocument();
    expect(screen.getByText("dragon.ctb")).toBeInTheDocument();
    for (const absent of ["Stopped", "Completed", "Duration", "Layers"])
      expect(screen.queryByText(absent)).toBeNull();
  });

  it("stands a stopped print that has no resin figures", () => {
    render(
      <LastPrintCard
        print={{
          ...completed,
          outcome: "stopped",
          layers_printed: 800,
          resin_volume_ml: null,
          resin_weight_g: null,
          resin_cost: null,
          resin_currency: null,
        }}
      />,
    );
    expect(screen.getByText(/^Stopped · /)).toBeInTheDocument();
    expect(screen.getByText("800 / 2,140")).toBeInTheDocument();
    expect(screen.queryByText("Volume")).toBeNull();
  });
});
