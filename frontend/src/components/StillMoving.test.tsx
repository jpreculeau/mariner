import { act, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { StillMoving } from "./StillMoving";
import { api, type CameraNow } from "@/lib/api";
import * as movement from "@/lib/movement";

const cells = (value: number) =>
  Array.from({ length: movement.WIDE * movement.HIGH }, (_, at) =>
    at < 400 ? value : (at % 12) * 9,
  );

/** The pictures of one camera, one more every 20 seconds. */
function camera(shades: number[], problem: CameraNow["problem"] = null) {
  URL.createObjectURL = vi.fn(() => "blob:a");
  URL.revokeObjectURL = vi.fn();
  let taken = 0;
  vi.spyOn(api, "cameras").mockImplementation(async () => {
    taken += 1;
    return {
      cameras: [{ id: "a", name: "Vat", taken_at: 1000 + taken * 20, problem }],
    };
  });
  vi.spyOn(api, "cameraPicture").mockImplementation(
    async () => new Blob([String(taken)]),
  );
  vi.spyOn(movement, "frameOf").mockImplementation(async (_, at) => ({
    at,
    print: at,
    cells: cells(shades[(at - 1000) / 20 - 1] ?? 0),
  }));
}

const show = () =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StillMoving />
    </QueryClientProvider>,
  );

async function after(pictures: number) {
  // One at a time: the page is drawn again after each.
  for (let picture = 0; picture < pictures; picture += 1) {
    await act(() => vi.advanceTimersByTimeAsync(5000));
  }
}

describe("what the camera says of a printer that is silent", () => {
  beforeEach(() => void vi.useFakeTimers());
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("is that something still moves", async () => {
    camera([10, 90, 20, 100, 30, 110]);
    show();
    await after(1);
    expect(
      screen.getByText(/looking for something that moves/),
    ).toBeInTheDocument();
    await after(4);
    expect(
      screen.getByText(/sees something move, last at .* seems to go on/),
    ).toBeInTheDocument();
  });

  it("is that nothing does, and that the print stopped only much later", async () => {
    camera(Array(80).fill(50));
    show();
    await after(20);
    const since = screen.getByText(
      /has seen nothing move since .* wait/,
    ).textContent!;
    expect(screen.queryByText(/probably stopped/)).toBeNull();
    await after(40);
    const time = /since (.*?)\. /.exec(since)![1];
    expect(
      screen.getByText(
        `The camera has seen nothing move since ${time}. If it sees the plate, the print has probably stopped.`,
      ),
    ).toBeInTheDocument();
  });

  it("is what the last of several cameras saw move", async () => {
    camera(Array(30).fill(50));
    // The second sees nothing move either, but from later on.
    const one = await api.cameras();
    let taken = 0;
    vi.mocked(api.cameras).mockImplementation(async () => {
      taken += 1;
      const at = 1000 + taken * 20;
      return {
        cameras: [
          { ...one.cameras[0], taken_at: at },
          {
            ...one.cameras[0],
            id: "b",
            taken_at: taken < 6 ? null : at,
          },
        ],
      };
    });
    show();
    await after(18);
    expect(screen.getByText(/is looking for/)).toBeInTheDocument();
    await after(8);
    const time = new Date((1000 + 6 * 20) * 1000).toLocaleTimeString("en-US", {
      hour: "numeric",
      minute: "2-digit",
    });
    expect(
      screen.getByText(new RegExp(`nothing move since ${time}`)),
    ).toBeInTheDocument();
  });

  it("is told by a camera that misses a picture now and then", async () => {
    camera(Array(40).fill(50));
    const { getMockImplementation } = vi.mocked(api.cameras);
    const whole = getMockImplementation()!;
    let asked = 0;
    vi.mocked(api.cameras).mockImplementation(async () => {
      asked += 1;
      const { cameras } = await whole();
      return asked % 8
        ? { cameras }
        : {
            cameras: cameras.map((one) => ({
              ...one,
              taken_at: null,
              problem: "unreachable" as const,
            })),
          };
    });
    show();
    await after(25);
    expect(screen.getByText(/has seen nothing move since/)).toBeInTheDocument();
  });

  it("still goes by a camera for two minutes after its last picture", async () => {
    // One sees the plate, the other a wall; the first then gives no more.
    camera([]);
    vi.mocked(movement.frameOf).mockImplementation(async (picture, at) => ({
      at,
      print: at,
      cells: cells((await picture.text()) === "a" ? ((at / 20) % 2) * 90 : 50),
    }));
    vi.mocked(api.cameraPicture).mockImplementation(
      async (id) => new Blob([id]),
    );
    let asked = 0;
    let fails = false;
    vi.mocked(api.cameras).mockImplementation(async () => {
      asked += 1;
      const at = 1000 + asked * 20;
      const one = { name: "Vat", taken_at: at, problem: null };
      return {
        cameras: [
          fails
            ? { ...one, id: "a", taken_at: null, problem: "unreachable" }
            : { ...one, id: "a" },
          { ...one, id: "b" },
        ],
      };
    });
    show();
    await after(60);
    expect(screen.getByText(/sees something move/)).toBeInTheDocument();
    fails = true;
    await after(20);
    expect(screen.getByText(/sees something move/)).toBeInTheDocument();
    await after(8);
    expect(screen.getByText(/probably stopped/)).toBeInTheDocument();
  });

  it("says nothing any more once its only camera is gone for long", async () => {
    camera([10, 90, 20, 100, 30, 110]);
    const { container } = show();
    await after(6);
    vi.mocked(api.cameras).mockResolvedValue({
      cameras: [
        { id: "a", name: "Vat", taken_at: null, problem: "unreachable" },
      ],
    });
    await after(10);
    expect(screen.getByText(/sees something move/)).toBeInTheDocument();
    await after(20);
    expect(container).toBeEmptyDOMElement();
  });

  it("is that it cannot tell, by pictures that cannot be read", async () => {
    camera(Array(40).fill(50));
    vi.mocked(movement.frameOf).mockRejectedValue(new Error("not a picture"));
    show();
    await after(30);
    expect(screen.getByText(/cannot tell whether/)).toBeInTheDocument();
  });

  it("is nothing with no camera, or one that gives no picture", async () => {
    camera([], "unreachable");
    const { container } = show();
    await after(4);
    expect(container).toBeEmptyDOMElement();
    vi.mocked(api.cameras).mockResolvedValue({ cameras: [] });
    await after(4);
    expect(container).toBeEmptyDOMElement();
  });
});
