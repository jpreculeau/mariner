import { fireEvent, render, screen, waitFor } from "@testing-library/react";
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

function show(current: Profile | null = null, saving = false) {
  const onUse = vi.fn().mockResolvedValue(undefined);
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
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
    vi.spyOn(api, "profiles").mockResolvedValue({ profiles: [one, two] });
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

    await pick("Maker Two");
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
    use();
    expect(onUse).toHaveBeenCalledWith(other);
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
