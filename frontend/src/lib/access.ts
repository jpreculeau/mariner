import { createContext, useContext } from "react";

/**
 * Where this page stands with the password: finding out, unable to
 * (Meepearl does not answer), shut (Meepearl cannot reach what it keeps),
 * at the first visit (one is to be chosen), to sign in, or in.
 */
export type Access =
  "checking" | "unreachable" | "shut" | "choose" | "sign-in" | "in";

export interface AccessState {
  access: Access;
  /** Ask Meepearl again where the page stands. */
  retry: () => void;
  /** When Meepearl last answered where the page stands (it changes with
   * every answer, even one that says the same). */
  answeredAt?: number;
  /** When Meepearl last could not be asked where the page stands. */
  failedAt?: number;
  /** Why Meepearl could not be asked, when `access` is "unreachable". */
  failure: unknown;
  /** Whether the page was signed in and no longer is, not by its own
   * doing: its session ended, or the password was changed or cleared
   * elsewhere. */
  signedOutUnasked: boolean;
  /** Choose the password, at the first visit. Rejects with the reason. */
  choosePassword: (password: string) => Promise<void>;
  /** Whether the page is seen from outside the local network. */
  fromInternet: boolean;
  /** Whether a one-time code is set up: asked for, from the Internet. */
  codeSet: boolean;
  /** Whether at least one access key is kept. */
  keysSet: boolean;
  /** Whether an access key can be used from where the page is open. */
  keysHere: boolean;
  /** Whether the password is taken from where the page is open: not
   * from the Internet, where only access keys may be. */
  passwordHere: boolean;
  /** Whether the computer can be shut down or restarted from here. */
  hostCommands: boolean;
  /** Rejects with the reason when the password is not taken. */
  signIn: (password: string, code?: string) => Promise<void>;
  /**
   * Sign in with an access key of this device. Rejects with the reason:
   * what Meepearl refused, or what the device did. The signal ends
   * the wait for the device.
   */
  signInWithKey: (signal?: AbortSignal) => Promise<void>;
  signOut: () => Promise<void>;
}

export const AccessContext = createContext<AccessState | null>(null);

/** Whether the page is seen from outside the local network, where known. */
export const useFromInternet = () =>
  useContext(AccessContext)?.fromInternet ?? false;

export function useAccess(): AccessState {
  const access = useContext(AccessContext);
  if (!access) throw new Error("useAccess needs an AccessProvider above it");
  return access;
}
