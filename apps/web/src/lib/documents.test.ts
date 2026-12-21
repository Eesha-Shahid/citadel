import { afterEach, describe, expect, it, vi } from "vitest";

import {
  countByGroup,
  type Document,
  fileKind,
  formatAdded,
  formatSize,
  metaLine,
  retryDocument,
  statusGroup,
} from "./documents";

function doc(overrides: Partial<Document> = {}): Document {
  return {
    id: "1",
    title: "Refund policy",
    filename: "Refund policy.pdf",
    content_type: "application/pdf",
    size_bytes: 860_160,
    status: "ready",
    error: null,
    warning: null,
    page_count: 12,
    created_at: "2026-12-17T08:00:00Z",
    processed_at: "2026-12-17T08:00:05Z",
    ...overrides,
  };
}

describe("statusGroup", () => {
  it("treats queued and processing as one 'reading' state", () => {
    expect(statusGroup(doc({ status: "queued" }))).toBe("reading");
    expect(statusGroup(doc({ status: "processing" }))).toBe("reading");
    expect(statusGroup(doc({ status: "ready" }))).toBe("ready");
    expect(statusGroup(doc({ status: "failed" }))).toBe("attention");
  });

  it("counts each group", () => {
    const docs = [doc(), doc({ status: "queued" }), doc({ status: "processing" }), doc({ status: "failed" })];
    expect(countByGroup(docs)).toEqual({ ready: 1, reading: 2, attention: 1 });
  });
});

describe("file details", () => {
  it("names the file type", () => {
    expect(fileKind(doc())).toEqual({ short: "PDF", long: "PDF" });
    expect(
      fileKind(doc({ content_type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document" })),
    ).toEqual({ short: "DOC", long: "Word" });
    expect(fileKind(doc({ content_type: null }))).toEqual({ short: "FILE", long: "File" });
  });

  it("formats sizes the way file managers do", () => {
    expect(formatSize(512)).toBe("512 B");
    expect(formatSize(860_160)).toBe("840 KB");
    expect(formatSize(4.1 * 1024 * 1024)).toBe("4.1 MB");
    expect(formatSize(41 * 1024 * 1024)).toBe("41 MB");
  });

  it("builds the meta line from what we know", () => {
    expect(metaLine(doc())).toBe("PDF / 12 pages / 840 KB");
    expect(metaLine(doc({ page_count: 1 }))).toBe("PDF / 1 page / 840 KB");
    // Still being read: no page count yet.
    expect(metaLine(doc({ page_count: null }))).toBe("PDF / 840 KB");
  });
});

describe("formatAdded", () => {
  const now = new Date("2026-12-17T12:00:00Z");

  it("says how long ago, then switches to a date", () => {
    expect(formatAdded("2026-12-17T11:59:40Z", now)).toBe("Just now");
    expect(formatAdded("2026-12-17T11:55:00Z", now)).toBe("5 min ago");
    expect(formatAdded("2026-12-17T10:00:00Z", now)).toBe("2h ago");
    expect(formatAdded("2026-12-16T09:00:00Z", now)).toBe("Yesterday");
    expect(formatAdded("2026-12-14T12:00:00Z", now)).toBe("3 days ago");
    expect(formatAdded("2026-12-06T12:00:00Z", now)).toBe("Dec 6");
    expect(formatAdded("2025-11-30T12:00:00Z", now)).toBe("Nov 30, 2025");
  });
});

describe("retryDocument", () => {
  afterEach(() => vi.unstubAllGlobals());

  function reply(status: number, body?: unknown) {
    const fetch = vi.fn().mockResolvedValue(
      new Response(body === undefined ? null : JSON.stringify(body), { status }),
    );
    vi.stubGlobal("fetch", fetch);
    return fetch;
  }

  it("posts to the retry endpoint through Next.js", async () => {
    const fetch = reply(200, {});

    expect(await retryDocument("org-1", "doc-1")).toBeNull();
    expect(fetch).toHaveBeenCalledWith("/api/orgs/org-1/documents/doc-1/retry", {
      method: "POST",
    });
  });

  it("passes on the API's own message", async () => {
    reply(409, { detail: "Only documents that couldn't be read can be tried again." });

    expect(await retryDocument("org-1", "doc-1")).toBe(
      "Only documents that couldn't be read can be tried again.",
    );
  });

  it("explains when Citadel can't be reached", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    expect(await retryDocument("org-1", "doc-1")).toMatch(/Couldn't reach Citadel/);
  });
});
