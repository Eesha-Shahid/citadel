import { afterEach, describe, expect, it, vi } from "vitest";

import { checkFile, explainUploadError, uploadFile } from "./upload";

const MB = 1024 * 1024;

describe("checkFile", () => {
  it("accepts the types the API can read", () => {
    for (const name of ["a.pdf", "b.docx", "c.txt", "d.md", "Shouty.PDF"]) {
      expect(checkFile({ name, size: 10 })).toBeNull();
    }
  });

  it("spots problems before uploading", () => {
    expect(checkFile({ name: "virus.exe", size: 10 })).toMatch(/Can't read this type/);
    expect(checkFile({ name: "no-extension", size: 10 })).toMatch(/Can't read this type/);
    expect(checkFile({ name: "empty.pdf", size: 0 })).toBe("This file is empty.");
    expect(checkFile({ name: "huge.pdf", size: 26 * MB })).toBe("Too big. Files can be up to 25 MB.");
    expect(checkFile({ name: "exactly.pdf", size: 25 * MB })).toBeNull();
  });
});

describe("explainUploadError", () => {
  it("passes on the API's own words when retrying won't help", () => {
    const duplicate = 'This file is already in this workspace as "Refund policy".';
    expect(explainUploadError(409, duplicate)).toEqual({ message: duplicate, canRetry: false });
    expect(explainUploadError(415, "Text files must be UTF-8.")).toEqual({
      message: "Text files must be UTF-8.",
      canRetry: false,
    });
  });

  it("offers a retry when it might work next time", () => {
    expect(explainUploadError(0)).toEqual({
      message: "Couldn't reach Citadel. Check your connection.",
      canRetry: true,
    });
    expect(explainUploadError(500)).toEqual({ message: "Something went wrong. Try again.", canRetry: true });
  });

  it("doesn't offer a retry when signed out", () => {
    expect(explainUploadError(401).canRetry).toBe(false);
  });
});

/** Just enough of XMLHttpRequest to drive uploadFile from a test. */
class FakeXHR {
  static last: FakeXHR;
  method = "";
  url = "";
  status = 0;
  responseText = "";
  body: FormData | null = null;
  upload: { onprogress: ((e: ProgressEvent) => void) | null } = { onprogress: null };
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;
  constructor() {
    FakeXHR.last = this;
  }
  open(method: string, url: string) {
    this.method = method;
    this.url = url;
  }
  send(body: FormData) {
    this.body = body;
  }
}

describe("uploadFile", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("posts the file, reports progress and resolves on 201", async () => {
    vi.stubGlobal("XMLHttpRequest", FakeXHR);
    const progress: number[] = [];
    const file = new File(["%PDF-1.7"], "policy.pdf");

    const done = uploadFile("org-1", file, (p) => progress.push(p));
    const xhr = FakeXHR.last;
    xhr.upload.onprogress?.({ lengthComputable: true, loaded: 50, total: 100 } as ProgressEvent);
    xhr.status = 201;
    xhr.onload?.();

    expect(await done).toEqual({ ok: true });
    expect(xhr.method).toBe("POST");
    expect(xhr.url).toBe("/api/orgs/org-1/documents");
    expect(xhr.body?.get("file")).toBe(file);
    expect(progress).toEqual([0.5]);
  });

  it("reads the API's error message", async () => {
    vi.stubGlobal("XMLHttpRequest", FakeXHR);

    const done = uploadFile("org-1", new File(["x"], "copy.pdf"), () => {});
    FakeXHR.last.status = 409;
    FakeXHR.last.responseText = JSON.stringify({ detail: 'Already here as "Policy".' });
    FakeXHR.last.onload?.();

    expect(await done).toEqual({ ok: false, message: 'Already here as "Policy".', canRetry: false });
  });

  it("treats a dropped connection as worth retrying", async () => {
    vi.stubGlobal("XMLHttpRequest", FakeXHR);

    const done = uploadFile("org-1", new File(["x"], "a.pdf"), () => {});
    FakeXHR.last.onerror?.();

    expect(await done).toMatchObject({ ok: false, canRetry: true });
  });
});