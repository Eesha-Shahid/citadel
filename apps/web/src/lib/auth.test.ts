import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, login, logout } from "./auth";

afterEach(() => vi.unstubAllGlobals());

/** A fake fetch that answers with this status and JSON body. */
function reply(status: number, body: unknown) {
  return vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status }));
}

describe("login", () => {
  it("returns the user when the API says yes", async () => {
    const user = { id: "u1", email: "eesha@acme.com", name: "Eesha" };
    const fetchMock = reply(200, user);
    vi.stubGlobal("fetch", fetchMock);

    await expect(login("eesha@acme.com", "correct-horse-1")).resolves.toEqual(user);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/auth/login",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("throws the API's message when the password is wrong", async () => {
    vi.stubGlobal("fetch", reply(401, { detail: "Incorrect email or password." }));

    const error = await login("eesha@acme.com", "nope").catch((e) => e);

    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(401);
    expect(error.message).toBe("Incorrect email or password.");
  });

  it("explains when the server can't be reached", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    const error = await login("eesha@acme.com", "x").catch((e) => e);

    expect(error.status).toBe(0);
    expect(error.message).toMatch(/can't reach citadel/i);
  });

});

describe("logout", () => {
  it("is happy with an empty 204 reply", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 204 })));

    await expect(logout()).resolves.toBeUndefined();
    expect(fetch).toHaveBeenCalledWith("/api/auth/logout", expect.objectContaining({ method: "POST" }));
  });
});