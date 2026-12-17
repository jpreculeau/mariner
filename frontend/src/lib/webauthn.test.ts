import { describe, it, expect, afterEach, vi } from "vitest";
import { forCreate, fromB64url, supported, toB64url } from "./webauthn";

describe("base64url", () => {
  it("reads text without padding", () => {
    expect(Array.from(fromB64url("AQID"))).toEqual([1, 2, 3]);
    // One and two bytes, where the padding would have been.
    expect(Array.from(fromB64url("AQ"))).toEqual([1]);
    expect(Array.from(fromB64url("AQI"))).toEqual([1, 2]);
  });

  it("reads the url-safe characters", () => {
    // 0xfb 0xff 0xfe is "+//+" in the usual alphabet, "-__-" here.
    expect(Array.from(fromB64url("-__-"))).toEqual([0xfb, 0xff, 0xfe]);
  });

  it("writes without padding, with the url-safe characters", () => {
    expect(toB64url(new Uint8Array([1]))).toBe("AQ");
    expect(toB64url(new Uint8Array([1, 2]))).toBe("AQI");
    expect(toB64url(new Uint8Array([0xfb, 0xff, 0xfe]))).toBe("-__-");
    expect(toB64url(new Uint8Array([]))).toBe("");
  });

  it("takes an ArrayBuffer as well", () => {
    expect(toB64url(new Uint8Array([1, 2, 3]).buffer)).toBe("AQID");
  });

  it("round-trips every length and byte", () => {
    for (let length = 0; length < 40; length++) {
      const bytes = Uint8Array.from({ length }, (_, i) => (i * 37 + 250) % 256);
      const text = toB64url(bytes);
      expect(text).not.toMatch(/[+/=]/);
      expect(Array.from(fromB64url(text))).toEqual(Array.from(bytes));
    }
  });
});

describe("supported", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("needs PublicKeyCredential and credentials.create", () => {
    vi.stubGlobal("PublicKeyCredential", function () {});
    Object.defineProperty(navigator, "credentials", {
      value: { create: vi.fn() },
      configurable: true,
    });
    expect(supported()).toBe(true);
    Object.defineProperty(navigator, "credentials", {
      value: {},
      configurable: true,
    });
    expect(supported()).toBe(false);
    Object.defineProperty(navigator, "credentials", {
      value: undefined,
      configurable: true,
    });
    expect(supported()).toBe(false);
  });

  it("is false without PublicKeyCredential", () => {
    Object.defineProperty(navigator, "credentials", {
      value: { create: vi.fn() },
      configurable: true,
    });
    vi.stubGlobal("PublicKeyCredential", undefined);
    expect(supported()).toBe(false);
  });
});

describe("forCreate", () => {
  const options = {
    challenge: "AQID",
    rp: { id: "mariner.example", name: "Mariner" },
    user: { id: "BAUG", name: "mariner", displayName: "Mariner" },
    pubKeyCredParams: [{ type: "public-key", alg: -7 }],
    excludeCredentials: [
      { type: "public-key", id: "-__-" },
      { type: "public-key", id: "AQ" },
    ],
    authenticatorSelection: { userVerification: "required" },
    attestation: "none",
    timeout: 60000,
    somethingNew: { kept: true },
  };

  it("turns the challenge, the user id and the excluded keys into bytes", () => {
    const made = forCreate(options);
    expect(Array.from(new Uint8Array(made.challenge as ArrayBuffer))).toEqual([
      1, 2, 3,
    ]);
    expect(Array.from(new Uint8Array(made.user.id as ArrayBuffer))).toEqual([
      4, 5, 6,
    ]);
    expect(
      made.excludeCredentials?.map((c) =>
        Array.from(new Uint8Array(c.id as ArrayBuffer)),
      ),
    ).toEqual([[0xfb, 0xff, 0xfe], [1]]);
  });

  it("passes the rest through, unknown fields too", () => {
    const made = forCreate(options) as unknown as Record<string, unknown>;
    expect(made.rp).toEqual(options.rp);
    expect(made.pubKeyCredParams).toEqual(options.pubKeyCredParams);
    expect(made.authenticatorSelection).toEqual(options.authenticatorSelection);
    expect(made.attestation).toBe("none");
    expect(made.timeout).toBe(60000);
    expect(made.somethingNew).toEqual({ kept: true });
    expect((made.user as { name: string }).name).toBe("mariner");
  });

  it("copes with no excluded keys", () => {
    const { excludeCredentials: _unused, ...without } = options;
    void _unused;
    expect(forCreate(without).excludeCredentials).toEqual([]);
  });
});
