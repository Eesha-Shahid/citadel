import { describe, expect, it } from "vitest";

import { safeNext } from "./redirect";

describe("safeNext", () => {
  it.each(["/documents", "/review?tab=open", "/orgs/123/ask"])("allows a page on our site: %s", (next) => {
    expect(safeNext(next)).toBe(next);
  });

  it.each([
    null,
    "",
    "https://evil.example",
    "//evil.example",
    "/\\evil.example",
    "javascript:alert(1)",
    "/login",
    "/signup?x=1",
  ])("falls back to / for %j", (next) => {
    expect(safeNext(next)).toBe("/");
  });
});