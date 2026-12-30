import { beforeEach, describe, expect, it, vi } from "vitest";
import type { FileListResponse } from "@/lib/api";
import {
  DEFAULT_PREFERENCES,
  loadPreferences,
  savePreferences,
  sortFileList,
} from "./fileSort";

// As the server sends it: newest first, folders and files apart.
const listing: FileListResponse = {
  directories: [
    { dirname: "zeta", last_modified: 300 },
    { dirname: ".cache", last_modified: 200 },
    { dirname: "alpha", last_modified: 100 },
  ],
  files: [
    {
      filename: "b.ctb",
      path: "b.ctb",
      can_be_printed: true,
      size_bytes: 10,
      last_modified: 40,
    },
    {
      filename: "._a.ctb",
      path: "._a.ctb",
      can_be_printed: false,
      size_bytes: 4096,
      last_modified: 30,
    },
    {
      filename: "part10.ctb",
      path: "part10.ctb",
      can_be_printed: true,
      size_bytes: 500,
      last_modified: 20,
    },
    {
      filename: "Part2.ctb",
      path: "Part2.ctb",
      can_be_printed: true,
      size_bytes: 30,
      last_modified: 10,
    },
  ],
};

function names(list: FileListResponse) {
  return {
    directories: list.directories.map((d) => d.dirname),
    files: list.files.map((f) => f.filename),
  };
}

describe("sortFileList", () => {
  it("keeps the server order by default", () => {
    expect(names(sortFileList(listing, DEFAULT_PREFERENCES))).toEqual({
      directories: ["zeta", ".cache", "alpha"],
      files: ["b.ctb", "._a.ctb", "part10.ctb", "Part2.ctb"],
    });
  });

  it("sorts by date, oldest first", () => {
    expect(
      names(
        sortFileList(listing, {
          ...DEFAULT_PREFERENCES,
          key: "modified",
          direction: "asc",
        }),
      ),
    ).toEqual({
      directories: ["alpha", ".cache", "zeta"],
      files: ["Part2.ctb", "part10.ctb", "._a.ctb", "b.ctb"],
    });
  });

  it("sorts names ignoring case, with numbers in numeric order", () => {
    const prefs = { ...DEFAULT_PREFERENCES, key: "name" as const };
    expect(
      names(sortFileList(listing, { ...prefs, direction: "asc" })),
    ).toEqual({
      directories: [".cache", "alpha", "zeta"],
      files: ["._a.ctb", "b.ctb", "Part2.ctb", "part10.ctb"],
    });
    expect(
      names(sortFileList(listing, { ...prefs, direction: "desc" })),
    ).toEqual({
      directories: ["zeta", "alpha", ".cache"],
      files: ["part10.ctb", "Part2.ctb", "b.ctb", "._a.ctb"],
    });
  });

  it("sorts files by size and keeps folders by name above them", () => {
    const prefs = { ...DEFAULT_PREFERENCES, key: "size" as const };
    expect(
      names(sortFileList(listing, { ...prefs, direction: "desc" })),
    ).toEqual({
      directories: [".cache", "alpha", "zeta"],
      files: ["._a.ctb", "part10.ctb", "Part2.ctb", "b.ctb"],
    });
    expect(
      names(sortFileList(listing, { ...prefs, direction: "asc" })),
    ).toEqual({
      directories: [".cache", "alpha", "zeta"],
      files: ["b.ctb", "Part2.ctb", "part10.ctb", "._a.ctb"],
    });
  });

  it("leaves out hidden files and folders when asked", () => {
    expect(
      names(
        sortFileList(listing, { ...DEFAULT_PREFERENCES, hideHidden: true }),
      ),
    ).toEqual({
      directories: ["zeta", "alpha"],
      files: ["b.ctb", "part10.ctb", "Part2.ctb"],
    });
  });

  it("does not reorder the listing it was given", () => {
    sortFileList(listing, { ...DEFAULT_PREFERENCES, key: "name" });
    expect(listing.files[0].filename).toBe("b.ctb");
  });
});

describe("file list preferences", () => {
  beforeEach(() => localStorage.clear());

  it("default to newest first with every file shown", () => {
    expect(loadPreferences()).toEqual({
      key: "modified",
      direction: "desc",
      hideHidden: false,
    });
  });

  it("are remembered", () => {
    savePreferences({ key: "size", direction: "asc", hideHidden: true });
    expect(loadPreferences()).toEqual({
      key: "size",
      direction: "asc",
      hideHidden: true,
    });
  });

  it("fall back to the defaults when the stored value is unusable", () => {
    localStorage.setItem("meepearl-file-list", "{not json");
    expect(loadPreferences()).toEqual(DEFAULT_PREFERENCES);

    localStorage.setItem(
      "meepearl-file-list",
      JSON.stringify({ key: "colour", direction: "up", hideHidden: true }),
    );
    expect(loadPreferences()).toEqual({
      ...DEFAULT_PREFERENCES,
      hideHidden: true,
    });

    localStorage.setItem(
      "meepearl-file-list",
      JSON.stringify({ key: "name", direction: "asc", hideHidden: "yes" }),
    );
    expect(loadPreferences()).toEqual({
      key: "name",
      direction: "asc",
      hideHidden: false,
    });
  });

  it("are not lost to a full or disabled storage", () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new DOMException("full", "QuotaExceededError");
    });

    expect(() =>
      savePreferences({ key: "name", direction: "asc", hideHidden: false }),
    ).not.toThrow();

    vi.restoreAllMocks();
  });
});
