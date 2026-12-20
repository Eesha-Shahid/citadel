/** File types the API can read. Checked here for speed; the API checks again. */
export const ACCEPTED = [".pdf", ".docx", ".txt", ".md"];
/** Must match max_upload_mb in the API's settings. */
export const MAX_UPLOAD_MB = 25;

/** A problem we can spot before uploading anything, or null if the file looks fine. */
export function checkFile(file: { name: string; size: number }): string | null {
  const dot = file.name.lastIndexOf(".");
  const ext = dot === -1 ? "" : file.name.slice(dot).toLowerCase();
  if (!ACCEPTED.includes(ext)) return "Can't read this type. Use PDF, Word, text or Markdown.";
  if (file.size === 0) return "This file is empty.";
  if (file.size > MAX_UPLOAD_MB * 1024 * 1024) return `Too big. Files can be up to ${MAX_UPLOAD_MB} MB.`;
  return null;
}

export type UploadResult = { ok: true } | { ok: false; message: string; canRetry: boolean };

/** Turns a failed upload into words, and says whether trying again could help. */
export function explainUploadError(status: number, detail?: string): { message: string; canRetry: boolean } {
  // These come with a message the API wrote for people. Retrying won't change them.
  if ((status === 409 || status === 413 || status === 415) && detail) {
    return { message: detail, canRetry: false };
  }
  if (status === 401) return { message: "Your session ended. Sign in again.", canRetry: false };
  if (status === 0) return { message: "Couldn't reach Citadel. Check your connection.", canRetry: true };
  return { message: "Something went wrong. Try again.", canRetry: true };
}

/**
 * Uploads one file and reports progress from 0 to 1.
 *
 * fetch() can't tell you how much of an upload has been sent yet, so this uses
 * the older XMLHttpRequest, which can.
 */
export function uploadFile(
  orgId: string,
  file: File,
  onProgress: (fraction: number) => void,
): Promise<UploadResult> {
  return new Promise((resolve) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `/api/orgs/${orgId}/documents`);

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total);
    };
    xhr.onload = () => {
      if (xhr.status === 201) return resolve({ ok: true });
      let detail: string | undefined;
      try {
        const body = JSON.parse(xhr.responseText);
        if (typeof body.detail === "string") detail = body.detail;
      } catch {
        // Not JSON. explainUploadError has a fallback.
      }
      resolve({ ok: false, ...explainUploadError(xhr.status, detail) });
    };
    xhr.onerror = () => resolve({ ok: false, ...explainUploadError(0) });

    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}