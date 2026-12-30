import { describe, it, expect, afterEach, vi } from "vitest";
import {
  assertionBody,
  canSignIn,
  forCreate,
  forGet,
  fromB64url,
  supported,
  toB64url,
} from "./webauthn";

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
    rp: { id: "meepearl.example", name: "Meepearl" },
    user: { id: "BAUG", name: "meepearl", displayName: "Meepearl" },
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
    expect((made.user as { name: string }).name).toBe("meepearl");
  });

  it("copes with no excluded keys", () => {
    const { excludeCredentials: _unused, ...without } = options;
    void _unused;
    expect(forCreate(without).excludeCredentials).toEqual([]);
  });
});

describe("canSignIn", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("needs PublicKeyCredential and credentials.get", () => {
    vi.stubGlobal("PublicKeyCredential", function () {});
    Object.defineProperty(navigator, "credentials", {
      value: { get: vi.fn() },
      configurable: true,
    });
    expect(canSignIn()).toBe(true);
    Object.defineProperty(navigator, "credentials", {
      value: { create: vi.fn() },
      configurable: true,
    });
    expect(canSignIn()).toBe(false);
    Object.defineProperty(navigator, "credentials", {
      value: undefined,
      configurable: true,
    });
    expect(canSignIn()).toBe(false);
  });

  it("is false without PublicKeyCredential", () => {
    Object.defineProperty(navigator, "credentials", {
      value: { get: vi.fn() },
      configurable: true,
    });
    vi.stubGlobal("PublicKeyCredential", undefined);
    expect(canSignIn()).toBe(false);
  });
});

describe("forGet", () => {
  it("turns the challenge into bytes and passes the rest", () => {
    const asked = forGet({
      challenge: "AQID",
      rpId: "meepearl.example",
      timeout: 120000,
      userVerification: "required",
      allowCredentials: [],
    });
    expect(Array.from(new Uint8Array(asked.challenge as ArrayBuffer))).toEqual([
      1, 2, 3,
    ]);
    expect(asked.rpId).toBe("meepearl.example");
    expect(asked.timeout).toBe(120000);
    expect(asked.userVerification).toBe("required");
    expect(asked.allowCredentials).toEqual([]);
  });

  it("asks for no particular key, whatever it was given", () => {
    const asked = forGet({
      challenge: "AQ",
      rpId: "meepearl.example",
      timeout: 1,
      userVerification: "required",
      allowCredentials: [{ type: "public-key", id: "AQ" }],
    } as never);
    expect(asked.allowCredentials).toEqual([]);
  });
});

describe("assertionBody", () => {
  const credential = (userHandle: ArrayBuffer | null) =>
    ({
      rawId: new Uint8Array([0xfb, 0xff, 0xfe]).buffer,
      response: {
        clientDataJSON: new Uint8Array([1, 2, 3]).buffer,
        authenticatorData: new Uint8Array([1, 2]).buffer,
        signature: new Uint8Array([1]).buffer,
        userHandle,
      },
    }) as unknown as PublicKeyCredential;

  it("gives every part as base64url text, and the challenge as it came", () => {
    expect(
      assertionBody(credential(new Uint8Array([4, 5, 6]).buffer), "AQID"),
    ).toEqual({
      challenge: "AQID",
      id: "-__-",
      client: "AQID",
      data: "AQI",
      signature: "AQ",
      userHandle: "BAUG",
    });
  });

  it("gives null for a user handle that is absent or empty", () => {
    expect(assertionBody(credential(null), "AQID").userHandle).toBeNull();
    expect(
      assertionBody(credential(new ArrayBuffer(0)), "AQID").userHandle,
    ).toBeNull();
    const without = credential(null);
    delete (without.response as unknown as Record<string, unknown>).userHandle;
    expect(assertionBody(without, "AQID").userHandle).toBeNull();
  });
});
