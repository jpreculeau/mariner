import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { SignIns } from "./SignIns";
import { api } from "@/lib/api";

const renderIt = () =>
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <SignIns />
    </QueryClientProvider>,
  );

const AT = Date.UTC(2026, 10, 13, 9, 30) / 1000;

describe("SignIns", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("lists what happened, with when and where from", async () => {
    vi.spyOn(api, "journal").mockResolvedValue({
      wrong_since_last_visit: 0,
      wrong_codes_since_last_visit: 0,
      entries: [
        { at: AT, what: "signed_in", from: "192.168.1.20", internet: false },
        {
          at: AT - 60,
          what: "wrong_password",
          from: "203.0.113.5",
          internet: true,
        },
      ],
    });
    renderIt();
    const table = await screen.findByRole("table", {
      name: "Recent sign-ins and attempts",
    });
    const rows = within(table).getAllByRole("row");
    // The headings, then the latest first.
    expect(rows).toHaveLength(3);
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((heading) => heading.textContent),
    ).toEqual(["When", "What", "Where from"]);
    expect(rows[1]).toHaveTextContent("Signed in");
    expect(rows[1]).toHaveTextContent("Local network (192.168.1.20)");
    expect(rows[2]).toHaveTextContent("Wrong password");
    expect(rows[2]).toHaveTextContent("Internet (203.0.113.5)");
    // A time a program can read, beside the one a person does.
    expect(rows[1].querySelector("time")).toHaveAttribute(
      "datetime",
      new Date(AT * 1000).toISOString(),
    );
  });

  it("words the lines written from a terminal", async () => {
    vi.spyOn(api, "journal").mockResolvedValue({
      wrong_since_last_visit: 0,
      wrong_codes_since_last_visit: 0,
      entries: [
        {
          at: AT,
          what: "password_reset_cli",
          from: "terminal",
          internet: false,
        },
        {
          at: AT - 1,
          what: "code_reset_cli",
          from: "terminal",
          internet: false,
        },
        {
          at: AT - 2,
          what: "passkeys_reset_cli",
          from: "terminal",
          internet: false,
        },
      ],
    });
    renderIt();
    const table = await screen.findByRole("table", {
      name: "Recent sign-ins and attempts",
    });
    expect(table).toHaveTextContent(
      "Password cleared from a terminal on the computer",
    );
    expect(table).toHaveTextContent(
      "One-time code removed from a terminal on the computer",
    );
    expect(table).toHaveTextContent(
      "Access keys removed from a terminal on the computer",
    );
  });

  it("shows the computer itself for a line written from a terminal", async () => {
    vi.spyOn(api, "journal").mockResolvedValue({
      wrong_since_last_visit: 0,
      wrong_codes_since_last_visit: 0,
      entries: [
        {
          at: AT,
          what: "password_reset_cli",
          from: "terminal",
          internet: false,
        },
        {
          at: AT - 60,
          what: "signed_in",
          from: "192.168.1.20",
          internet: false,
        },
      ],
    });
    renderIt();
    const table = await screen.findByRole("table", {
      name: "Recent sign-ins and attempts",
    });
    const rows = within(table).getAllByRole("row");
    const places = (row: HTMLElement) =>
      within(row).getAllByRole("cell")[2].textContent;
    expect(places(rows[1])).toBe("This computer");
    expect(places(rows[2])).toBe("Local network (192.168.1.20)");
  });

  it("says how many wrong ones one line stands for", async () => {
    vi.spyOn(api, "journal").mockResolvedValue({
      wrong_since_last_visit: 0,
      wrong_codes_since_last_visit: 0,
      entries: [
        {
          at: AT,
          what: "wrong_password",
          from: "203.0.113.5",
          internet: true,
          count: 12,
        },
        { at: AT - 5, what: "wrong_code", from: "203.0.113.5", internet: true },
        {
          at: AT - 9,
          what: "code_locked",
          from: "203.0.113.5",
          internet: true,
        },
      ],
    });
    renderIt();
    const table = await screen.findByRole("table");
    const rows = within(table).getAllByRole("row");
    expect(rows[1]).toHaveTextContent("Wrong password, 12 times");
    expect(rows[2]).toHaveTextContent("Right password, wrong one-time code");
    expect(rows[3]).toHaveTextContent(
      "Password sign-in closed from the Internet until someone signs in from the local network",
    );
  });

  it("words the entries about access keys, and the setting", async () => {
    const entry = (what: string, index: number) => ({
      at: AT - index,
      what,
      from: "203.0.113.5",
      internet: true,
    });
    vi.spyOn(api, "journal").mockResolvedValue({
      wrong_since_last_visit: 0,
      wrong_codes_since_last_visit: 0,
      entries: [
        "passkey_signed_in",
        "passkey_refused",
        "passkey_copied",
        "passkeys_only_on",
        "passkeys_only_off",
        "passkey_added",
        "passkey_removed",
      ].map(entry),
    });
    renderIt();
    const rows = within(await screen.findByRole("table")).getAllByRole("row");
    expect(
      rows
        .slice(1)
        .map((row) => (row as HTMLTableRowElement).cells[1].textContent),
    ).toEqual([
      "Signed in with an access key",
      "Access key refused",
      "To check: Access key refused: it may have been copied",
      "Only access keys from the Internet: turned on",
      "Only access keys from the Internet: turned off",
      "Access key added",
      "Access key removed",
    ]);
  });

  it("sets apart the entry that asks something of the owner, with words", async () => {
    vi.spyOn(api, "journal").mockResolvedValue({
      wrong_since_last_visit: 0,
      wrong_codes_since_last_visit: 0,
      entries: [
        {
          at: AT,
          what: "passkey_copied",
          from: "203.0.113.5",
          internet: true,
        },
        {
          at: AT - 1,
          what: "signed_in",
          from: "192.168.1.20",
          internet: false,
        },
      ],
    });
    renderIt();
    const rows = within(await screen.findByRole("table")).getAllByRole("row");
    const cell = (row: HTMLElement) => (row as HTMLTableRowElement).cells[1];
    // Said in words, which a screen reader gets, and in the danger colour.
    const cue = within(cell(rows[1])).getByText("To check:");
    expect(cue).toHaveClass("text-danger");
    expect(cell(rows[1])).toHaveTextContent(
      "To check: Access key refused: it may have been copied",
    );
    expect(within(cell(rows[2])).queryByText("To check:")).toBeNull();
    expect(cell(rows[2]).textContent).toBe("Signed in");
  });

  it("says how many tried since the visit before", async () => {
    vi.spyOn(api, "journal").mockResolvedValue({
      wrong_since_last_visit: 3,
      wrong_codes_since_last_visit: 0,
      entries: [
        { at: AT, what: "signed_in", from: "192.168.1.20", internet: false },
      ],
    });
    renderIt();
    expect(
      await screen.findByText(
        "3 wrong passwords were sent since your previous visit.",
      ),
    ).toBeInTheDocument();
  });

  it("says when the right password came with wrong codes", async () => {
    vi.spyOn(api, "journal").mockResolvedValue({
      wrong_since_last_visit: 0,
      wrong_codes_since_last_visit: 4,
      entries: [],
    });
    renderIt();
    expect(
      await screen.findByText(
        "The right password was sent 4 times with a wrong one-time code since your previous visit. If that was not you mistyping a code, or using one a second time, somebody else knows your password: change it in Settings.",
      ),
    ).toBeInTheDocument();
  });

  it("says that there were more than it remembers", async () => {
    vi.spyOn(api, "journal").mockResolvedValue({
      wrong_since_last_visit: 50,
      wrong_codes_since_last_visit: 0,
      wrong_since_last_visit_or_more: true,
      entries: [],
    });
    renderIt();
    expect(
      await screen.findByText(
        "50 wrong passwords or more were sent since your previous visit.",
      ),
    ).toBeInTheDocument();
  });

  it("says so when the count was lost altogether", async () => {
    vi.spyOn(api, "journal").mockResolvedValue({
      wrong_since_last_visit: 0,
      wrong_codes_since_last_visit: 0,
      wrong_since_last_visit_or_more: true,
      entries: [],
    });
    renderIt();
    expect(
      await screen.findByText(
        "Wrong passwords were sent since your previous visit, too many for Meepearl to keep count.",
      ),
    ).toBeInTheDocument();
  });

  it("says nothing of wrong passwords when there were none", async () => {
    vi.spyOn(api, "journal").mockResolvedValue({
      wrong_since_last_visit: 0,
      wrong_codes_since_last_visit: 0,
      wrong_since_last_visit_or_more: false,
      entries: [],
    });
    renderIt();
    await screen.findByText("Nothing yet.");
    expect(screen.queryByText(/wrong password/i)).not.toBeInTheDocument();
  });

  it("says it in the singular for one", async () => {
    vi.spyOn(api, "journal").mockResolvedValue({
      wrong_since_last_visit: 1,
      wrong_codes_since_last_visit: 0,
      entries: [],
    });
    renderIt();
    expect(
      await screen.findByText(
        "1 wrong password was sent since your previous visit.",
      ),
    ).toBeInTheDocument();
  });

  it("says so when there is nothing yet", async () => {
    vi.spyOn(api, "journal").mockResolvedValue({
      wrong_since_last_visit: 0,
      wrong_codes_since_last_visit: 0,
      entries: [],
    });
    renderIt();
    expect(await screen.findByText("Nothing yet.")).toBeInTheDocument();
    expect(screen.queryByRole("table")).toBeNull();
    expect(screen.queryByText(/since your previous visit/)).toBeNull();
  });

  it("says so when it cannot be read", async () => {
    vi.spyOn(api, "journal").mockRejectedValue(new Error("no"));
    renderIt();
    expect(
      await screen.findByText("The journal could not be read."),
    ).toBeInTheDocument();
  });

  it("shows what it does not know of as it is named", async () => {
    // Noted by a newer Meepearl than this page.
    vi.spyOn(api, "journal").mockResolvedValue({
      wrong_since_last_visit: 0,
      wrong_codes_since_last_visit: 0,
      entries: [
        {
          at: AT,
          what: "something_new",
          from: "192.168.1.20",
          internet: false,
        },
      ],
    });
    renderIt();
    expect(await screen.findByText("something_new")).toBeInTheDocument();
  });
});
