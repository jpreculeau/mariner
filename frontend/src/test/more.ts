import { fireEvent, screen } from "@testing-library/react";

/** What is behind "More actions": opened first where it is not yet. */
export function fromMore(name: string, more = "More actions", role = "button") {
  if (!screen.queryByRole(role, { name })) {
    fireEvent.click(screen.getByRole("button", { name: more }));
  }
  return screen.getByRole(role, { name });
}
