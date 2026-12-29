import { createContext } from "react";

/**
 * What the two ways to sign in on one card tell each other, so that only
 * one alert is shown at a time: the one of the way that was tried last.
 */
export interface SignInAlerts {
  /** How many password sign-ins have started: a change clears the key's alert. */
  passwordStarted: number;
  /** A key sign-in has started: the password's alert is cleared. */
  keyStarted: () => void;
}

export const SignInAlertsContext = createContext<SignInAlerts>({
  passwordStarted: 0,
  keyStarted: () => {},
});
