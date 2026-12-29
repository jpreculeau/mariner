import type { ToTypeAgain } from "@/lib/api";

// As the server has it: what is larger is none of its files.
const LARGEST = 500_000;

export interface Backup {
  /** The file as it is, to be sent. */
  content: string;
  /** Seconds since the epoch. */
  madeAt: number;
}

/**
 * What a file picked as a backup holds; null where it is clearly none. The
 * server looks at all the rest. Rejects where the file cannot be read.
 */
export async function readBackup(file: Blob): Promise<Backup | null> {
  if (file.size > LARGEST) return null;
  const content = await file.text();
  try {
    const held = JSON.parse(content);
    const madeAt = held?.made_at;
    const isOne =
      typeof held?.meepearl_backup === "number" &&
      typeof madeAt === "number" &&
      !Number.isNaN(new Date(madeAt * 1000).getTime());
    return isOne ? { content, madeAt } : null;
  } catch {
    return null;
  }
}

/** By the day, for the reader to tell one from another. */
export function backupFileName(now: Date): string {
  const two = (value: number) => String(value).padStart(2, "0");
  return `meepearl-${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}.json`;
}

/** The tab of the settings where each is typed. */
export const TYPED_IN = {
  settings: { tab: "printer", title: "settings.printer" },
  home_assistant: { tab: "equipment", title: "equipment.title" },
  mqtt: { tab: "equipment", title: "equipment.title" },
  robots: { tab: "equipment", title: "equipment.title" },
  cameras: { tab: "equipment", title: "equipment.title" },
} as const satisfies Record<ToTypeAgain, { tab: string; title: string }>;
