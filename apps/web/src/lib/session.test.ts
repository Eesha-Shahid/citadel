import { describe, expect, it } from "vitest";

import { isSessionFresh } from "./session";

/** Builds a token shaped like the API's. The signature part is fake, which is fine here. */
function tokenExpiringAt(secondsSinceEpoch: number) {
  const encode = (value: object) => btoa(JSON.stringify(value)).replace(/=+$/, "");
  return `${encode({ alg: "HS256", typ: "JWT" })}.${encode({ sub: "u1", exp: secondsSinceEpoch })}.signature`;
}

const NOW = Date.UTC(2026, 11, 15, 12, 0, 0);
const IN_AN_HOUR = NOW / 1000 + 3600;
const AN_HOUR_AGO = NOW / 1000 - 3600;

describe("isSessionFresh", () => {
  it("is true for a token that hasn't expired", () => {
    expect(isSessionFresh(tokenExpiringAt(IN_AN_HOUR), NOW)).toBe(true);
  });

  it("is false for an expired token", () => {
    expect(isSessionFresh(tokenExpiringAt(AN_HOUR_AGO), NOW)).toBe(false);
  });

  it.each([undefined, "", "not-a-token", "a.!!!.c"])("is false for %j", (token) => {
    expect(isSessionFresh(token, NOW)).toBe(false);
  });
});