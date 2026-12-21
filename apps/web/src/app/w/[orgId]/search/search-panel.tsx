"use client";

import { Search, TriangleAlert } from "lucide-react";
import { type FormEvent, Fragment, useState } from "react";

import { Button } from "@/components/ui/button";
import {
  type HeadlinePart,
  matchedByLabel,
  type SearchResponse,
  type SearchResult,
  searchDocuments,
} from "@/lib/search";

type State =
  | { kind: "idle" }
  | { kind: "searching" }
  | { kind: "done"; data: SearchResponse }
  | { kind: "failed"; message: string };

/**
 * The search box and its results. The question lives only in this component's
 * state, never in the URL, so it doesn't end up in history or server logs.
 */
export function SearchPanel({
  orgId,
  documentCount,
}: {
  orgId: string;
  documentCount: number;
}) {
  const [query, setQuery] = useState("");
  const [state, setState] = useState<State>({ kind: "idle" });

  async function search(event: FormEvent) {
    event.preventDefault();
    const question = query.trim();
    if (!question || state.kind === "searching") return;
    setState({ kind: "searching" });
    const outcome = await searchDocuments(orgId, question);
    setState(
      outcome.ok
        ? { kind: "done", data: outcome.data }
        : { kind: "failed", message: outcome.message },
    );
  }

  return (
    <>
      <form onSubmit={search} role="search" className="mt-6">
        <label
          htmlFor="search-query"
          className="mb-1.5 block text-[13px] font-[480]"
        >
          Your question
        </label>
        <div className="flex gap-2">
          <div className="relative min-w-0 flex-1">
            <Search
              size={16}
              className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-faint"
              aria-hidden="true"
            />
            <input
              id="search-query"
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              maxLength={500}
              autoFocus
              autoComplete="off"
              placeholder="How long do refunds take?"
              className="h-9 w-full rounded-lg border border-line bg-white pr-3 pl-9 text-[14px] shadow-[0_1px_2px_rgba(28,27,34,.03)] outline-none transition placeholder:text-faint focus:border-violet focus:shadow-[0_0_0_3px_#F1EEFE] pointer-coarse:h-11"
            />
          </div>
          <Button
            type="submit"
            loading={state.kind === "searching"}
            className="pointer-coarse:h-11"
          >
            Search
          </Button>
        </div>
      </form>

      <div aria-live="polite" className="mt-6">
        {state.kind === "idle" && (
          <p className="text-[13px] text-muted">
            Ask in your own words. Citadel looks for passages that mean the same
            thing, and for exact words like names and codes, across{" "}
            {documentCount} {documentCount === 1 ? "document" : "documents"}.
          </p>
        )}
        {state.kind === "searching" && <ResultsSkeleton />}
        {state.kind === "failed" && (
          <p
            role="alert"
            className="flex items-start gap-1.5 text-[14px] text-coral"
          >
            <TriangleAlert
              size={15}
              className="mt-0.5 shrink-0"
              aria-hidden="true"
            />
            {state.message}
          </p>
        )}
        {state.kind === "done" && <Results data={state.data} />}
      </div>
    </>
  );
}

function Results({ data }: { data: SearchResponse }) {
  return (
    <>
      {data.degraded && (
        <p className="mb-3 flex items-start gap-1.5 rounded-lg border border-[#F3E3C4] bg-amber-soft px-3 py-2 text-[13px] text-amber">
          <TriangleAlert
            size={14}
            className="mt-[3px] shrink-0"
            aria-hidden="true"
          />
          Search by meaning is unavailable right now, so these results only
          match your words.
        </p>
      )}
      {data.results.length === 0 ? (
        <section className="rounded-2xl border border-line bg-white px-6 py-10 text-center">
          <h2 className="text-[15px] font-semibold">No passages match</h2>
          <p className="mt-1 text-[14px] text-muted">
            Try other words, or a shorter question about one thing.
          </p>
        </section>
      ) : (
        <>
          <p className="num mb-2 text-[13px] text-muted">
            {data.results.length}{" "}
            {data.results.length === 1 ? "passage" : "passages"}, best match
            first
          </p>
          <ol className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-white shadow-[0_1px_2px_rgba(28,27,34,0.04)]">
            {data.results.map((result) => (
              <Passage key={result.chunk_id} result={result} />
            ))}
          </ol>
        </>
      )}
    </>
  );
}

function Passage({ result }: { result: SearchResult }) {
  const [open, setOpen] = useState(false);
  // The snippet says "…" wherever it skipped text, so then there's more to show.
  const cut = result.headline.some((part) => part.text.includes("…"));

  return (
    <li className="px-5 py-4">
      <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
        <span className="text-[14px] font-medium">{result.document_title}</span>
        <span className="num text-[13px] text-muted">Page {result.page}</span>
      </div>
      <p className="mt-1.5 text-[14px] leading-[1.6] whitespace-pre-line">
        {open ? result.text : <Headline parts={result.headline} />}
      </p>
      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1">
        <span className="text-[12px] text-faint">
          {matchedByLabel(result.matched_by)}
        </span>
        {cut && (
          <button
            type="button"
            onClick={() => setOpen(!open)}
            aria-expanded={open}
            className="-mx-1 h-7 rounded-md px-1 text-[13px] font-medium text-violet hover:text-violet-deep hover:underline focus-visible:outline-2 focus-visible:outline-violet"
          >
            {open ? "Show less" : "Show the whole passage"}
          </button>
        )}
      </div>
    </li>
  );
}

/**
 * The snippet, with the question's words highlighted. React escapes every
 * part as plain text, so nothing in a document can turn into HTML here.
 */
function Headline({ parts }: { parts: HeadlinePart[] }) {
  return parts.map((part, i) =>
    part.match ? (
      <mark
        key={i}
        // A same-colour ring instead of padding: it looks padded but takes no
        // space, so "LK" + "-404" stay one word instead of "LK -404".
        className="rounded-[2px] bg-violet-soft text-violet-deep shadow-[0_0_0_2px_var(--color-violet-soft)]"
      >
        {part.text}
      </mark>
    ) : (
      <Fragment key={i}>{part.text}</Fragment>
    ),
  );
}

function ResultsSkeleton() {
  return (
    <div
      aria-label="Searching"
      className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-white"
    >
      {[0, 1, 2].map((row) => (
        <div
          key={row}
          className="animate-pulse px-5 py-4 motion-reduce:animate-none"
        >
          <span className="block h-4 w-40 rounded bg-[#EDEDF1]" />
          <span className="mt-2.5 block h-3.5 w-full rounded bg-[#F3F3F6]" />
          <span className="mt-1.5 block h-3.5 w-5/6 rounded bg-[#F3F3F6]" />
        </div>
      ))}
    </div>
  );
}