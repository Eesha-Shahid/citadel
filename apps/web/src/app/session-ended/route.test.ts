// @vitest-environment node
import { NextRequest } from "next/server";
import { describe, expect, it } from "vitest";

import { GET } from "./route";

describe("GET /session-ended", () => {
  it("deletes the session cookie and sends you to sign in", () => {
    const response = GET(new NextRequest("http://localhost:3000/session-ended"));

    expect(response.headers.get("location")).toBe("http://localhost:3000/login");
    expect(response.headers.get("set-cookie")).toMatch(/citadel_session=;/);
  });
});