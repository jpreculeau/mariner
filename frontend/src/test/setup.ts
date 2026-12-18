import "@testing-library/jest-dom/vitest";
import { focusManager } from "@tanstack/react-query";

// A test that says the page lost or regained focus leaves TanStack Query
// believing it. `undefined` is the documented way back: the manager goes
// back to reading document.visibilityState. Done here, after every test,
// so that a test which fails halfway cannot leave it set for the next.
afterEach(() => {
  focusManager.setFocused(undefined);
});

Object.defineProperty(window, "matchMedia", {
  writable: true,
  value: (query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => {},
  }),
});
