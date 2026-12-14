// @vitest-environment node
import { NextRequest } from "next/server";
import { describe, expect, it } from "vitest";

import { proxy } from "./proxy";

function token(expiresInSeconds: number) {
  const encode = (value: object) => btoa(JSON.stringify(value)).replace(/=+$/, "");
  const exp = Math.floor(Date.now() / 1000) + expiresInSeconds;
  return `${encode({ alg: "HS256" })}.${encode({ sub: "u1", exp })}.signature`;
}

function visit(path: string, cookie?: string) {
  const request = new NextRequest(`http://localhost:3000${path}`);
  if (cookie) request.cookies.set("citadel_session", cookie);
  return proxy(request);
}

describe("proxy", () => {
  it("sends signed-out people to sign in, remembering where they were going", () => {
    const response = visit("/documents?tab=ready");

    expect(response.status).toBe(307);
    expect(response.headers.get("location")).toBe(
      "http://localhost:3000/login?next=%2Fdocuments%3Ftab%3Dready",
    );
  });

  it("lets signed-in people through", () => {
    const response = visit("/documents", token(3600));

    expect(response.headers.get("location")).toBeNull();
  });

  it("keeps signed-in people away from the sign-in page", () => {
    const response = visit("/login", token(3600));

    expect(response.headers.get("location")).toBe("http://localhost:3000/");
  });

  it("treats an expired session as signed out and clears the cookie", () => {
    const response = visit("/documents", token(-60));

    expect(response.headers.get("location")).toContain("/login");
    expect(response.headers.get("set-cookie")).toMatch(/citadel_session=;/);
  });

  it("lets anyone see the sign-in page", () => {
    expect(visit("/login").headers.get("location")).toBeNull();
  });

  it("always lets people reach /session-ended, signed in or not", () => {
    expect(visit("/session-ended").headers.get("location")).toBeNull();
    expect(visit("/session-ended", token(3600)).headers.get("location")).toBeNull();
  });
});