import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Resins, VatResin } from "./Resins";
import { api, ApiError, type Resins as Held } from "@/lib/api";
import { FIELD } from "@/lib/printerModels";

const two: Held = {
  resins: [
    { name: "Aqua", colour: "#00c8c8" },
    { name: "Grey", colour: "#808080" },
  ],
  in_vat: "Grey",
};

function show(what: ReactElement, held: Held) {
  vi.spyOn(api, "resins").mockResolvedValue(held);
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>{what}</MemoryRouter>
    </QueryClientProvider>,
  );
}

const vat = () => screen.findByRole("combobox", { name: "Resin in the vat" });
const chosen = (select: HTMLElement) =>
  (select as HTMLSelectElement).selectedOptions[0].textContent;

describe("the resin in the vat, before a print", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("is not spoken of where no resin was added", async () => {
    const { container } = show(<VatResin last="Grey" />, {
      resins: [],
      in_vat: null,
    });
    await waitFor(() => expect(api.resins).toHaveBeenCalled());
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(container).toBeEmptyDOMElement();
  });

  it("is a list like the others", async () => {
    show(<VatResin last={null} />, two);
    expect(await vat()).toHaveClass(...FIELD.split(" "));
  });

  it("is the one said before, and is changed by picking another", async () => {
    const put = vi
      .spyOn(api, "resinInVat")
      .mockImplementation(async (name) => ({ ...two, in_vat: name }));
    show(<VatResin last="Grey" />, two);
    const select = await vat();
    expect(chosen(select)).toBe("Grey");
    expect(screen.queryByText(/Last printed/)).toBeNull();
    fireEvent.change(select, { target: { value: "0" } });
    // The file was printed with another one.
    expect(await screen.findByText("Last printed with Grey.")).toBeVisible();
    expect(chosen(select)).toBe("Aqua");
    fireEvent.change(select, { target: { value: "-1" } });
    await waitFor(() => expect(chosen(select)).toBe("Not said"));
    expect(put.mock.calls).toEqual([["Aqua"], [null]]);
  });

  it("shows what is picked at once, and sends the last one picked", async () => {
    const answers: ((held: Held) => void)[] = [];
    const put = vi
      .spyOn(api, "resinInVat")
      .mockImplementation(() => new Promise((done) => answers.push(done)));
    show(<VatResin last="Aqua" />, two);
    const select = await vat();
    // There before it is needed, for those who listen to the page.
    fireEvent.change(select, { target: { value: "0" } });
    expect(chosen(select)).toBe("Aqua");
    expect(screen.getByRole("status")).toBeEmptyDOMElement();
    expect(screen.getByRole("status")).not.toHaveClass("empty:hidden");
    await waitFor(() => expect(put).toHaveBeenCalledTimes(1));
    fireEvent.change(select, { target: { value: "1" } });
    fireEvent.change(select, { target: { value: "-1" } });
    expect(chosen(select)).toBe("Not said");
    answers[0]({ ...two, in_vat: "Aqua" });
    await waitFor(() => expect(put).toHaveBeenCalledTimes(2));
    expect(chosen(select)).toBe("Not said");
    answers[1]({ ...two, in_vat: null });
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(put.mock.calls).toEqual([["Aqua"], [null]]);
    expect(chosen(select)).toBe("Not said");
  });

  it("says why it could not be changed, and stays as it was", async () => {
    vi.spyOn(api, "resinInVat").mockRejectedValue(
      new ApiError(404, "It is not there.", "resin_not_found"),
    );
    show(<VatResin last={null} />, two);
    const select = await vat();
    fireEvent.change(select, { target: { value: "0" } });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "It is not there.",
    );
    expect(chosen(select)).toBe("Grey");
    expect(api.resins).toHaveBeenCalledTimes(2);
  });
});

describe("the resins in the settings", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("are added by a name and a colour", async () => {
    const add = vi.spyOn(api, "addResin").mockResolvedValue({
      resins: [two.resins[0]],
      in_vat: "Aqua",
    });
    show(<Resins />, { resins: [], in_vat: null });
    const name = await screen.findByLabelText("Name of the resin");
    expect(screen.queryByRole("list")).toBeNull();
    expect(screen.getByRole("button", { name: "Add" })).toBeDisabled();
    fireEvent.change(name, { target: { value: " Aqua " } });
    fireEvent.change(screen.getByLabelText("Colour"), {
      target: { value: "#00c8c8" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add" }));
    expect(
      within(await screen.findByRole("list")).getByText("Aqua"),
    ).toBeVisible();
    expect(add).toHaveBeenCalledWith("Aqua", "#00c8c8");
    expect(chosen(await vat())).toBe("Aqua");
    // Ready for the next one.
    expect(name).toHaveValue("");
    expect(name).toHaveFocus();
  });

  it("lead to the pieces to try one with", async () => {
    show(<Resins />, two);
    expect(
      await screen.findByRole("link", { name: /Print a test piece/ }),
    ).toHaveAttribute("href", "/files/test-pieces");
  });

  it("are removed, and focus has a place then", async () => {
    vi.spyOn(api, "removeResin").mockResolvedValue({
      resins: [two.resins[0]],
      in_vat: null,
    });
    show(<Resins />, two);
    const remove = await screen.findByRole("button", { name: "Remove Grey" });
    remove.focus();
    fireEvent.click(remove);
    await waitFor(() => expect(remove).not.toBeInTheDocument());
    expect(api.removeResin).toHaveBeenCalledWith("Grey");
    expect(chosen(await vat())).toBe("Not said");
    expect(screen.getByLabelText("Name of the resin")).toHaveFocus();
  });

  it("are added once however often that is pressed", async () => {
    const add = vi
      .spyOn(api, "addResin")
      .mockReturnValue(new Promise(() => {}));
    show(<Resins />, two);
    const name = await screen.findByLabelText("Name of the resin");
    fireEvent.change(name, { target: { value: "Clear" } });
    fireEvent.submit(name.closest("form")!);
    fireEvent.submit(name.closest("form")!);
    await waitFor(() => expect(add).toHaveBeenCalled());
    expect(add).toHaveBeenCalledTimes(1);
  });

  it("keep what was typed when it is refused", async () => {
    vi.spyOn(api, "addResin").mockRejectedValue(
      new ApiError(409, "Too many.", "resins_full"),
    );
    show(<Resins />, two);
    const name = await screen.findByLabelText("Name of the resin");
    fireEvent.change(name, { target: { value: "Clear" } });
    fireEvent.click(screen.getByRole("button", { name: "Add" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Too many.");
    expect(name).toHaveValue("Clear");
  });
});
