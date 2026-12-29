import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { PrinterProfile } from "@/components/PrinterProfile";
import { api, ApiError, type PrinterProfile as Profile } from "@/lib/api";
import { LanguageProvider } from "@/lib/i18n/LanguageProvider";

const one: Profile = {
  brand: "Maker",
  model: "One",
  resolution: "3840x2400",
  xyz_size: "192.5x120x200",
  sources: ["https://maker.example/one"],
};
const two: Profile = { ...one, model: "Two", vat_ml: 300 };

const newClient = () =>
  new QueryClient({ defaultOptions: { queries: { retry: false } } });

function show(
  current: Profile | null = null,
  saving = false,
  client = newClient(),
) {
  const onUse = vi.fn().mockResolvedValue(undefined);
  render(
    <QueryClientProvider client={client}>
      <LanguageProvider>
        <PrinterProfile current={current} saving={saving} onUse={onUse} />
      </LanguageProvider>
    </QueryClientProvider>,
  );
  return onUse;
}

const give = (content: string) => {
  const input = screen.getByTestId("profile-file");
  // A browser has the name of the file there; jsdom does not.
  Object.defineProperty(input, "value", { value: "p.toml", writable: true });
  fireEvent.change(input, {
    target: { files: [new File([content], "p.toml")] },
  });
};
const pick = async (name: string) => {
  const select = await screen.findByLabelText("Model");
  const option = screen.getByRole<HTMLOptionElement>("option", { name });
  fireEvent.change(select, { target: { value: option.value } });
};
const use = () =>
  fireEvent.click(screen.getByRole("button", { name: "Use this model" }));

describe("PrinterProfile", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(api, "profiles").mockResolvedValue({
      profiles: [one, two],
      added: [],
    });
  });

  it("uses the model picked, once asked to", async () => {
    const onUse = show();
    expect(await screen.findByLabelText("Model")).toHaveDisplayValue(
      "Not chosen",
    );
    // There, and part of the page, before it has anything to say.
    const region = document.querySelector("[aria-live=polite]");
    expect(region).toBeEmptyDOMElement();
    expect(region?.className).not.toMatch(/hidden/);
    use();
    expect(onUse).not.toHaveBeenCalled();
    // In colour once it does something, and not before.
    const button = screen.getByRole("button", { name: "Use this model" });
    expect(button).toHaveClass("bg-secondary");

    await pick("Maker Two");
    expect(button).toHaveClass("bg-primary");
    expect(region).toHaveTextContent("Maker Two");
    expect(screen.getByText("Screen: 3840 × 2400 pixels")).toBeVisible();
    expect(
      screen.getByText("Build volume: 192.5 × 120 × 200 mm"),
    ).toBeVisible();
    expect(screen.getByText("Vat: 300 ml")).toBeVisible();
    expect(onUse).not.toHaveBeenCalled();
    use();
    expect(onUse).toHaveBeenCalledWith(two);
  });

  it("can do without a model again", async () => {
    const onUse = show(one);
    expect(await screen.findByText("Vat: capacity not known")).toBeVisible();
    await pick("Not chosen");
    use();
    expect(onUse).toHaveBeenCalledWith(null);
  });

  it("shows what a file says before it is used", async () => {
    const other = { ...one, model: "Other" };
    const read = vi
      .spyOn(api, "readProfile")
      .mockResolvedValue({ profile: other });
    const onUse = show(one);
    await screen.findByLabelText("Model");
    give("brand");

    await waitFor(() =>
      expect(screen.getByLabelText("Model")).toHaveDisplayValue(
        "Maker Other (from a file)",
      ),
    );
    expect(read).toHaveBeenCalledTimes(1);
    // For the same file to be given again once corrected.
    expect(screen.getByTestId<HTMLInputElement>("profile-file").value).toBe("");
    expect(screen.getByText(/it is not in use yet/)).toBeVisible();
    expect(onUse).not.toHaveBeenCalled();
    const add = vi.spyOn(api, "addProfile").mockResolvedValue({
      profiles: [one, other, two],
      added: [other],
      profile: other,
    });
    use();
    // It joins the list, to be found there another time.
    await waitFor(() => expect(onUse).toHaveBeenCalledWith(other));
    expect(add).toHaveBeenCalledWith(other, null);
    expect(screen.getByLabelText("Model")).toHaveDisplayValue(
      "Maker Other (added by you)",
    );
  });

  it("puts what a file says in the place of the model of that name", async () => {
    const better = { ...one, vat_ml: 250 };
    vi.spyOn(api, "readProfile").mockResolvedValue({ profile: better });
    const add = vi
      .spyOn(api, "addProfile")
      .mockRejectedValue(new ApiError(500, "It broke."));
    const onUse = show(one);
    await screen.findByLabelText("Model");
    give("brand");
    await screen.findByText("Vat: 250 ml");
    use();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Something went wrong",
    );
    expect(add).toHaveBeenCalledWith(better, one);
    // Not kept: not used either.
    expect(onUse).not.toHaveBeenCalled();
  });

  const press = async (name: string) =>
    fireEvent.click(await screen.findByRole("button", { name }));
  const type = (label: string, value: string, nth = 0) =>
    fireEvent.change(screen.getAllByLabelText(label)[nth], {
      target: { value },
    });

  it("adds a model typed by hand, and uses it", async () => {
    const mine = {
      brand: "Mine",
      model: "Big",
      resolution: "7680x4320",
      xyz_size: "218.88x123.12x260",
      vat_ml: 1000,
    };
    const add = vi.spyOn(api, "addProfile").mockResolvedValue({
      profiles: [one, two, mine],
      added: [mine],
      profile: mine,
    });
    const onUse = show(one);
    await press("Add a model");
    expect(screen.getByLabelText("Brand")).toHaveFocus();
    type("Brand", "Mine");
    type("Model", "Big");
    type("Width", "7680");
    type("Height", " 4320 ");
    type("Width", "218,88", 1);
    type("Depth", "123.12");
    type("Height", "260", 1);
    type("What the vat holds, in millilitres (if you know it)", "1000");
    await press("Add and use");
    await waitFor(() => expect(onUse).toHaveBeenCalledWith(mine));
    expect(add).toHaveBeenCalledWith(mine, null);
    expect(screen.getByLabelText("Model")).toHaveDisplayValue(
      "Mine Big (added by you)",
    );
    expect(screen.getByLabelText("Model")).toHaveFocus();
  });

  it("says by the field what cannot be taken, and leaves the rest", async () => {
    const add = vi
      .spyOn(api, "addProfile")
      .mockRejectedValue(
        new ApiError(
          400,
          "x",
          "profile_not_valid",
          undefined,
          false,
          undefined,
          "xyz_size",
        ),
      );
    show(one);
    await press("Add a model");
    type("Brand", "Mine");
    type("What the vat holds, in millilitres (if you know it)", "a lot");
    await press("Add and use");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Type three numbers above zero",
    );
    // The first of the three.
    expect(screen.getAllByLabelText("Width")[1]).toHaveFocus();
    expect(screen.getAllByLabelText("Width")[1]).toBeInvalid();
    expect(screen.getByLabelText("Brand")).toHaveValue("Mine");
    // Sent as it was typed, for the server to refuse.
    expect(add.mock.calls[0][0].vat_ml).toBe("a lot");

    add.mockRejectedValue(
      new ApiError(409, "Already there.", "profile_exists"),
    );
    await press("Add and use");
    expect(await screen.findByText("Already there.")).toBeVisible();
    await press("Cancel");
    expect(await screen.findByLabelText("Model")).toHaveDisplayValue(
      "Maker One",
    );
  });

  it("changes a model, say to give what its vat holds", async () => {
    const add = vi.spyOn(api, "addProfile").mockResolvedValue({
      profiles: [{ ...one, vat_ml: 300 }, two],
      added: [{ ...one, vat_ml: 300 }],
      profile: { ...one, vat_ml: 300 },
    });
    const onUse = show(two);
    await pick("Maker One");
    await press("Change this model");
    expect(screen.getAllByLabelText("Width")[1]).toHaveValue("192.5");
    type("What the vat holds, in millilitres (if you know it)", "300");
    await press("Save");
    expect(await screen.findByText("Vat: 300 ml")).toBeVisible();
    expect(add).toHaveBeenCalledWith({ ...one, vat_ml: 300 }, one);
    // Changed only: another one is in use.
    expect(onUse).not.toHaveBeenCalled();
  });

  it("says what the printer has of its own, which others are told", async () => {
    const add = vi.spyOn(api, "addProfile").mockResolvedValue({
      profiles: [one, two],
      added: [one],
      profile: one,
    });
    const client = newClient();
    const again = vi.spyOn(client, "invalidateQueries");
    show(two, false, client);
    await pick("Maker One");
    await press("Change this model");
    fireEvent.click(screen.getByRole("checkbox", { name: "A fan" }));
    await press("Save");
    await waitFor(() =>
      expect(add).toHaveBeenCalledWith({ ...one, built_in: ["fan"] }, one),
    );
    for (const key of ["upkeep", "home-assistant"]) {
      expect(again).toHaveBeenCalledWith({ queryKey: [key] });
    }
  });

  it("keeps what is being typed when it goes with what is around it", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const client = newClient();
    show(one, false, client);
    await press("Add a model");
    type("Brand", "Mine");
    cleanup();
    // As long as a print.
    await vi.advanceTimersByTimeAsync(12 * 60 * 60 * 1000);
    show(one, false, client);
    expect(await screen.findByLabelText("Brand")).toHaveValue("Mine");
    // Nobody asked for it to be there now.
    expect(screen.getByLabelText("Brand")).not.toHaveFocus();
    await press("Cancel");
    cleanup();
    show(one, false, client);
    expect(await screen.findByRole("combobox")).toBeVisible();
    await press("Add a model");
    expect(screen.getByLabelText("Brand")).toHaveValue("");
    vi.useRealTimers();
  });

  it("does not take a thousand millilitres for one", async () => {
    const add = vi
      .spyOn(api, "addProfile")
      .mockReturnValue(new Promise(() => {}));
    show(one);
    await press("Add a model");
    type("What the vat holds, in millilitres (if you know it)", "1,000");
    await press("Add and use");
    // As it was typed: the server refuses it and says why.
    expect(add.mock.calls[0][0].vat_ml).toBe("1,000");
  });

  it("sends once, and is not left while it does", async () => {
    let answer = () => {};
    const mine = { ...one, model: "Mine" };
    const add = vi.spyOn(api, "addProfile").mockImplementation(
      () =>
        new Promise((resolve) => {
          answer = () =>
            resolve({ profiles: [mine], added: [mine], profile: mine });
        }),
    );
    const onUse = show(one);
    await press("Add a model");
    await press("Add and use");
    await press("Add and use");
    await press("Cancel");
    expect(screen.getByLabelText("Brand")).toBeVisible();
    act(() => answer());
    await waitFor(() => expect(onUse).toHaveBeenCalledWith(mine));
    expect(add).toHaveBeenCalledTimes(1);
  });

  it("adds what a file says once", async () => {
    vi.spyOn(api, "readProfile").mockResolvedValue({
      profile: { ...one, model: "Other" },
    });
    const add = vi
      .spyOn(api, "addProfile")
      .mockReturnValue(new Promise(() => {}));
    show(one);
    await screen.findByLabelText("Model");
    give("brand");
    await screen.findByText(/it is not in use yet/);
    use();
    use();
    expect(add).toHaveBeenCalledTimes(1);
  });

  it("changes the one in use that was never added", async () => {
    const old = { ...one, model: "Old" };
    const better = { ...old, vat_ml: 300 };
    const add = vi.spyOn(api, "addProfile").mockResolvedValue({
      profiles: [one, better, two],
      added: [better],
      profile: better,
    });
    const refresh = vi.spyOn(QueryClient.prototype, "invalidateQueries");
    show(old);
    await screen.findByLabelText("Model");
    expect(screen.queryByRole("button", { name: /Remove/ })).toBeNull();
    await press("Change this model");
    type("What the vat holds, in millilitres (if you know it)", "300");
    await press("Save");
    await waitFor(() => expect(add).toHaveBeenCalledWith(better, old));
    await waitFor(() =>
      expect(refresh).toHaveBeenCalledWith({ queryKey: ["settings"] }),
    );
  });

  it("removes only what was added, once that is confirmed", async () => {
    vi.mocked(api.profiles).mockResolvedValue({
      profiles: [one, two],
      added: [two],
    });
    const remove = vi
      .spyOn(api, "removeProfile")
      .mockResolvedValue({ profiles: [one], added: [] });
    show(one);
    await screen.findByLabelText("Model");
    expect(screen.queryByRole("button", { name: /Remove/ })).toBeNull();
    await pick("Maker Two (added by you)");
    await press("Remove this model");
    const dialog = await screen.findByRole("dialog", {
      name: "Remove Maker Two?",
    });
    expect(remove).not.toHaveBeenCalled();
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Remove this model" }),
    );
    expect(await screen.findByText("The model was removed.")).toBeVisible();
    expect(remove).toHaveBeenCalledWith(two);
    expect(screen.queryByRole("option", { name: /Two/ })).toBeNull();
    await waitFor(() => expect(screen.getByLabelText("Model")).toHaveFocus());
  });

  it("says when a file is not a profile, and keeps what was there", async () => {
    vi.spyOn(api, "readProfile").mockRejectedValue(
      new ApiError(
        400,
        "Nothing was changed: model is missing.",
        "profile_not_valid",
      ),
    );
    show(one);
    await screen.findByLabelText("Model");
    give("x");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Nothing was changed: model is missing.",
    );
    expect(screen.getByLabelText("Model")).toHaveDisplayValue("Maker One");
  });

  it("says so when a file says what is already in use", async () => {
    vi.spyOn(api, "readProfile").mockResolvedValue({ profile: { ...one } });
    show(one);
    await screen.findByLabelText("Model");
    give("brand");
    expect(
      await screen.findByText(/It says what is already in use/),
    ).toBeVisible();
  });

  it("asks for one change at a time", async () => {
    const onUse = show(one, true);
    await screen.findByLabelText("Model");
    await pick("Maker Two");
    use();
    expect(onUse).not.toHaveBeenCalled();
  });

  it("says that the models could not be had, and asks again", async () => {
    vi.mocked(api.profiles).mockRejectedValueOnce(
      new ApiError(500, "It broke."),
    );
    show(one);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Something went wrong",
    );
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByLabelText("Model")).toBeVisible();
  });

  it("exports the model in use, and no other", async () => {
    // Asked for as the rest is: a link would not carry the page's key.
    const asked = vi.spyOn(globalThis, "fetch").mockImplementation(
      async () =>
        new Response("brand", {
          headers: {
            "Content-Disposition": 'attachment; filename="maker-mine.toml"',
          },
        }),
    );
    URL.createObjectURL = vi.fn().mockReturnValue("blob:x");
    URL.revokeObjectURL = vi.fn();
    const saved: string[] = [];
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      saved.push(`${this.download} ${this.href}`);
    });
    show({ ...one, model: "Mine" });
    expect(await screen.findByLabelText("Model")).toHaveDisplayValue(
      "Maker Mine (from a file)",
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Export this profile" }),
    );
    await waitFor(() => expect(saved).toEqual(["maker-mine.toml blob:x"]));
    expect(asked.mock.calls.at(-1)?.[0]).toBe("/api/profiles/chosen.toml");

    await pick("Maker One");
    expect(screen.queryByRole("button", { name: /Export/ })).toBeNull();
  });

  it("says when the profile could not be exported", async () => {
    vi.spyOn(api, "exportProfile").mockRejectedValue(
      new ApiError(500, "It broke."),
    );
    show(one);
    fireEvent.click(
      await screen.findByRole("button", { name: "Export this profile" }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Something went wrong",
    );
  });
});
