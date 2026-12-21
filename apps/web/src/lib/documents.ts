/** A document, as the API sends it. Matches DocumentOut in the API. */
export type Document = {
  id: string;
  title: string;
  filename: string | null;
  content_type: string | null;
  size_bytes: number | null;
  status: "queued" | "processing" | "ready" | "failed";
  error: string | null;
  /** Ready, but something about the text may make it harder to find. */
  warning: string | null;
  page_count: number | null;
  created_at: string;
  processed_at: string | null;
};

/**
 * The three states people care about. "Queued" and "processing" are two steps
 * of the same thing from where they sit: Citadel is still reading it.
 */
export type StatusGroup = "ready" | "reading" | "attention";

export function statusGroup(doc: Document): StatusGroup {
  if (doc.status === "ready") return "ready";
  if (doc.status === "failed") return "attention";
  return "reading";
}

export function countByGroup(docs: Document[]): Record<StatusGroup, number> {
  const counts = { ready: 0, reading: 0, attention: 0 };
  for (const doc of docs) counts[statusGroup(doc)] += 1;
  return counts;
}

const KINDS: Record<string, { short: string; long: string }> = {
  "application/pdf": { short: "PDF", long: "PDF" },
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document": {
    short: "DOC",
    long: "Word",
  },
  "text/markdown": { short: "MD", long: "Markdown" },
  "text/plain": { short: "TXT", long: "Text" },
};

/** "PDF" for the little badge, "PDF" or "Word" for the meta line. */
export function fileKind(doc: Pick<Document, "content_type">): { short: string; long: string } {
  return KINDS[doc.content_type ?? ""] ?? { short: "FILE", long: "File" };
}

/** 840 KB, 4.1 MB. Uses 1024, like file managers do. */
export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${Math.round(kb)} KB`;
  const mb = kb / 1024;
  return `${mb < 10 ? mb.toFixed(1) : Math.round(mb)} MB`;
}

/** "PDF / 12 pages / 840 KB". Leaves out what we don't know yet. */
export function metaLine(doc: Document): string {
  const parts = [fileKind(doc).long];
  if (doc.page_count) parts.push(`${doc.page_count} ${doc.page_count === 1 ? "page" : "pages"}`);
  if (doc.size_bytes !== null) parts.push(formatSize(doc.size_bytes));
  return parts.join(" / ");
}

/** "Just now", "5 min ago", "2h ago", "Yesterday", "3 days ago", then "Dec 6". */
export function formatAdded(iso: string, now: Date = new Date()): string {
  const then = new Date(iso);
  const minutes = Math.floor((now.getTime() - then.getTime()) / 60_000);
  if (minutes < 1) return "Just now";
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days === 1) return "Yesterday";
  if (days < 7) return `${days} days ago`;
  return then.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    // Only show the year when it isn't this year.
    year: then.getFullYear() === now.getFullYear() ? undefined : "numeric",
  });
}

/**
 * Asks Citadel to read a failed document again, through Next.js (/api/...).
 * Returns null when it worked, or a message that is safe to show people.
 */
export async function retryDocument(orgId: string, documentId: string): Promise<string | null> {
  let res: Response;
  try {
    res = await fetch(`/api/orgs/${orgId}/documents/${documentId}/retry`, { method: "POST" });
  } catch {
    // fetch only throws when the request never reached a server.
    return "Couldn't reach Citadel. Check your connection.";
  }
  if (res.ok) return null;
  if (res.status === 401) return "Your session ended. Sign in again.";
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
  } catch {
    // Not JSON. Fall through to the friendly default.
  }
  return "Something went wrong on our side. Please try again.";
}
