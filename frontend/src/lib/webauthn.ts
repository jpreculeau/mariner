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

/** What Mariner sends to have a key made: ids and challenge as text. */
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
