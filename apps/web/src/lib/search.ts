/** A piece of a passage's snippet. Matches are the question's own words. */
export type HeadlinePart = { text: string; match: boolean };

/** One passage that matched, as the API sends it. Matches SearchResult in the API. */
export type SearchResult = {
  chunk_id: string;
  document_id: string;
  document_title: string;
  page: number;
  text: string;
  score: number;
  /** Which search found it. Both means it matched by meaning and by words. */
  matched_by: ("meaning" | "words")[];
  /** The part that shows why it matched: the words around each match. */
  headline: HeadlinePart[];
};

export type SearchResponse = {
  query: string;
  /** True when search by meaning was down, so results only match words. */
  degraded: boolean;
  results: SearchResult[];
};

export type SearchOutcome =
  | { ok: true; data: SearchResponse }
  | { ok: false; message: string };

/**
 * Searches a workspace's documents, through Next.js (/api/...).
 *
 * A POST, so the question stays out of URLs, browser history and server logs.
 */
export async function searchDocuments(
  orgId: string,
  query: string,
): Promise<SearchOutcome> {
  let res: Response;
  try {
    res = await fetch(`/api/orgs/${orgId}/search`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
    });
  } catch {
    // fetch only throws when the request never reached a server.
    return {
      ok: false,
      message: "Couldn't reach Citadel. Check your connection.",
    };
  }
  if (res.ok) return { ok: true, data: (await res.json()) as SearchResponse };
  if (res.status === 401)
    return { ok: false, message: "Your session ended. Sign in again." };
  return { ok: false, message: "Search didn't work this time. Try again." };
}

/** "Matched by meaning", "Matched by words", or "Matched by meaning and words". */
export function matchedByLabel(matchedBy: SearchResult["matched_by"]): string {
  if (matchedBy.length === 2) return "Matched by meaning and words";
  return matchedBy[0] === "words" ? "Matched by words" : "Matched by meaning";
}