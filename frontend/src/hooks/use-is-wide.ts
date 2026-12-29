import { useSyncExternalStore } from "react";

// As `lg` in the stylesheet: the menu is in the bar, and there is room for a
// column beside the page.
const WIDE = "(min-width: 1024px)";

const listen = (told: () => void) => {
  const query = window.matchMedia?.(WIDE);
  query?.addEventListener("change", told);
  return () => query?.removeEventListener("change", told);
};

export const useIsWide = () =>
  useSyncExternalStore(
    listen,
    () => window.matchMedia?.(WIDE).matches ?? false,
  );
