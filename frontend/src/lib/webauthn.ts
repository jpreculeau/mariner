/** What the browser's access-key interface needs, and gives, as text. */

/** Bytes from base64url text, with or without padding. */
export function fromB64url(text: string): Uint8Array {
  const plain = text.replace(/-/g, "+").replace(/_/g, "/");
  const padded = plain + "=".repeat((4 - (plain.length % 4)) % 4);
  const binary = atob(padded);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

/** Base64url text, without padding, of bytes. */
export function toB64url(bytes: ArrayBuffer | Uint8Array): string {
  const view = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  let binary = "";
  for (const byte of view) binary += String.fromCharCode(byte);
  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

/** Whether this browser can make an access key. */
export function supported(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.PublicKeyCredential === "function" &&
    typeof navigator.credentials?.create === "function"
  );
}

/** Whether this browser can sign in with an access key. */
export function canSignIn(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.PublicKeyCredential === "function" &&
    typeof navigator.credentials?.get === "function"
  );
}

/** What Meepearl sends to have a key made: ids and challenge as text. */
export interface CreationOptions {
  challenge: string;
  user: { id: string; name: string; displayName: string };
  excludeCredentials?: { type: string; id: string }[];
  [more: string]: unknown;
}

/** The same, as the browser takes it: the three kinds of fields as bytes. */
export function forCreate(
  options: CreationOptions,
): PublicKeyCredentialCreationOptions {
  const bytes = (text: string) => fromB64url(text).buffer as ArrayBuffer;
  return {
    ...options,
    challenge: bytes(options.challenge),
    user: { ...options.user, id: bytes(options.user.id) },
    excludeCredentials: (options.excludeCredentials ?? []).map((one) => ({
      ...one,
      id: bytes(one.id),
    })) as PublicKeyCredentialDescriptor[],
  } as unknown as PublicKeyCredentialCreationOptions;
}

/** What Meepearl sends to have the device sign in: as text. */
export interface RequestOptions {
  challenge: string;
  rpId: string;
  timeout: number;
  userVerification: UserVerificationRequirement;
  allowCredentials?: unknown;
}

/**
 * The same, as the browser takes it. No key is named: the device offers
 * the one it holds for this Meepearl.
 */
export function forGet(
  options: RequestOptions,
): PublicKeyCredentialRequestOptions {
  return {
    challenge: fromB64url(options.challenge).buffer as ArrayBuffer,
    rpId: options.rpId,
    timeout: options.timeout,
    userVerification: options.userVerification,
    allowCredentials: [],
  };
}

/** What Meepearl is sent to sign in: every part as base64url text. */
export interface AssertionBody {
  challenge: string;
  id: string;
  client: string;
  data: string;
  signature: string;
  userHandle: string | null;
}

/** What the device signed, as Meepearl takes it. */
export function assertionBody(
  credential: PublicKeyCredential,
  challenge: string,
): AssertionBody {
  const response = credential.response as AuthenticatorAssertionResponse;
  const handle = response.userHandle;
  return {
    // As it was given: Meepearl looks for it as it is.
    challenge,
    id: toB64url(credential.rawId),
    client: toB64url(response.clientDataJSON),
    data: toB64url(response.authenticatorData),
    signature: toB64url(response.signature),
    // None, or an empty one, is none.
    userHandle: handle && handle.byteLength > 0 ? toB64url(handle) : null,
  };
}
