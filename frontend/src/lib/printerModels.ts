import type { QueryClient } from "@tanstack/react-query";
import type { EquipmentKind, PrinterProfile } from "@/lib/api";

export const FIELD =
  "flex h-10 w-full rounded-md border border-input bg-background px-3 py-1 text-base shadow-sm ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring aria-[invalid=true]:border-danger";

export const fullName = (profile: PrinterProfile) =>
  `${profile.brand} ${profile.model}`;

export const same = (
  one: PrinterProfile | null,
  other: PrinterProfile | null,
) => JSON.stringify(one) === JSON.stringify(other);

/** Whether both are of the same brand and name, whatever their figures. */
export const sameName = (one: PrinterProfile, other: PrinterProfile) =>
  one.brand.toLowerCase() === other.brand.toLowerCase() &&
  one.model.toLowerCase() === other.model.toLowerCase();

/** The printer is another, or has other things of its own: what was read and
 * depends on it is read again. */
export function printerChanged(queryClient: QueryClient) {
  for (const key of ["fileDetails", "upkeep", "home-assistant"]) {
    queryClient.invalidateQueries({ queryKey: [key] });
  }
}

/** Where what is being typed of a model is held, until it is sent or left. */
export const MODEL_DRAFT = ["modelDraft"];

export interface ModelDraft {
  /** The model being changed; null, a new one. */
  was: PrinterProfile | null;
  brand: string;
  model: string;
  screen: string[];
  volume: string[];
  vat: string;
  builtIn: EquipmentKind[];
}
