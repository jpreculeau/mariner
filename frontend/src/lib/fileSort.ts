import type { DirectoryEntry, FileEntry, FileListResponse } from "@/lib/api";

export type SortKey = "modified" | "name" | "size";
export type SortDirection = "asc" | "desc";

export interface FileListPreferences {
  key: SortKey;
  direction: SortDirection;
  hideHidden: boolean;
}

/** Newest first, every file shown: the order the server has always used. */
export const DEFAULT_PREFERENCES: FileListPreferences = {
  key: "modified",
  direction: "desc",
  hideHidden: false,
};

export const SORT_OPTIONS: {
  value: `${SortKey}-${SortDirection}`;
  label: string;
}[] = [
  { value: "modified-desc", label: "Newest first" },
  { value: "modified-asc", label: "Oldest first" },
  { value: "name-asc", label: "Name, A to Z" },
  { value: "name-desc", label: "Name, Z to A" },
  { value: "size-desc", label: "Largest first" },
  { value: "size-asc", label: "Smallest first" },
];

const STORAGE_KEY = "mariner-file-list";

const SORT_KEYS: SortKey[] = ["modified", "name", "size"];
const DIRECTIONS: SortDirection[] = ["asc", "desc"];

export function loadPreferences(): FileListPreferences {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return DEFAULT_PREFERENCES;
    const stored = JSON.parse(raw) as Partial<FileListPreferences>;
    return {
      key: SORT_KEYS.includes(stored.key as SortKey)
        ? (stored.key as SortKey)
        : DEFAULT_PREFERENCES.key,
      direction: DIRECTIONS.includes(stored.direction as SortDirection)
        ? (stored.direction as SortDirection)
        : DEFAULT_PREFERENCES.direction,
      hideHidden:
        typeof stored.hideHidden === "boolean"
          ? stored.hideHidden
          : DEFAULT_PREFERENCES.hideHidden,
    };
  } catch {
    // Unreadable or blocked storage: fall back to the defaults.
    return DEFAULT_PREFERENCES;
  }
}

export function savePreferences(preferences: FileListPreferences): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(preferences));
  } catch {
    // Storage can be full or disabled; the choice then lasts for this visit.
  }
}

const collator = new Intl.Collator(undefined, {
  numeric: true,
  sensitivity: "base",
});

/** Dotfiles, including the `._` files macOS leaves on USB drives. */
export function isHidden(name: string): boolean {
  return name.startsWith(".");
}

function compareFiles(a: FileEntry, b: FileEntry, key: SortKey): number {
  switch (key) {
    case "name":
      return collator.compare(a.filename, b.filename);
    case "size":
      return (a.size_bytes ?? 0) - (b.size_bytes ?? 0);
    case "modified":
      return (a.last_modified ?? 0) - (b.last_modified ?? 0);
  }
}

function compareDirectories(
  a: DirectoryEntry,
  b: DirectoryEntry,
  key: SortKey,
): number {
  if (key === "modified") {
    return (a.last_modified ?? 0) - (b.last_modified ?? 0);
  }
  return collator.compare(a.dirname, b.dirname);
}

/**
 * Sorts folders and files separately, so folders stay together above the
 * files. Folders have no size: sorting by size orders them by name, A to Z.
 * Entries that compare equal keep the order the server sent them in.
 */
export function sortFileList(
  list: FileListResponse,
  { key, direction, hideHidden }: FileListPreferences,
): FileListResponse {
  const sign = direction === "asc" ? 1 : -1;
  const directories = list.directories
    .filter((d) => !(hideHidden && isHidden(d.dirname)))
    .sort((a, b) =>
      key === "size"
        ? compareDirectories(a, b, key)
        : sign * compareDirectories(a, b, key),
    );
  const files = list.files
    .filter((f) => !(hideHidden && isHidden(f.filename)))
    .sort((a, b) => sign * compareFiles(a, b, key));
  return { directories, files };
}
