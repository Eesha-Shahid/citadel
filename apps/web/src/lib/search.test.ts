import { afterEach, describe, expect, it, vi } from "vitest";

import { matchedByLabel, searchDocuments } from "./search";

afterEach(() => vi.unstubAllGlobals());

function reply(status: number, body?: unknown) {
  const fetch = vi
    .fn()
    .mockResolvedValue(new Response(body === undefined ? null : JSON.stringify(body), { status }));
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

describe("searchDocuments", () => {
  it("posts the question, so it never ends up in a URL", async () => {
    const fetch = reply(200, { query: "refunds", degraded: false, results: [] });

    const outcome = await searchDocuments("org-1", "refunds");

    expect(outcome).toEqual({ ok: true, data: { query: "refunds", degraded: false, results: [] } });
    expect(fetch).toHaveBeenCalledWith("/api/orgs/org-1/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: "refunds" }),
    });
  });

  it("says when the session has ended", async () => {
    reply(401, { detail: "Not signed in" });
    expect(await searchDocuments("org-1", "refunds")).toEqual({
      ok: false,
      message: "Your session ended. Sign in again.",
    });
  });

  it("explains when Citadel can't be reached", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const outcome = await searchDocuments("org-1", "refunds");
    expect(outcome.ok).toBe(false);
  });
});

describe("matchedByLabel", () => {
  it("names how a passage was found", () => {
    expect(matchedByLabel(["meaning"])).toBe("Matched by meaning");
    expect(matchedByLabel(["words"])).toBe("Matched by words");
    expect(matchedByLabel(["meaning", "words"])).toBe("Matched by meaning and words");
  });
});