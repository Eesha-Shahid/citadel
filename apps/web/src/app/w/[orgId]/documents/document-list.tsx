"use client";

import { CircleCheck, LoaderCircle, Plus, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { buttonClass } from "@/components/ui/button";
import {
  countByGroup,
  type Document,
  fileKind,
  formatAdded,
  metaLine,
  type StatusGroup,
  statusGroup,
} from "@/lib/documents";
import { useRefreshWhile } from "@/lib/use-refresh-while";

type Filter = "all" | StatusGroup;

const FILTERS: { id: Filter; label: string; dot?: string }[] = [
  { id: "all", label: "All" },
  { id: "ready", label: "Ready" },
  { id: "reading", label: "Reading", dot: "bg-amber" },
  { id: "attention", label: "Needs attention", dot: "bg-coral" },
];

export function DocumentList({ documents }: { documents: Document[] }) {
  const [filter, setFilter] = useState<Filter>("all");
  const counts = { all: documents.length, ...countByGroup(documents) };
  const shown = filter === "all" ? documents : documents.filter((d) => statusGroup(d) === filter);

  // Keep checking while anything is still being read, so "Reading" turns into
  // "Ready" (or "Needs attention") without a reload.
  useRefreshWhile(counts.reading > 0);

  return (
    <>
      {/* Only show a filter when there's something in it. "All" always shows. */}
      <div
        className="mt-6 flex w-fit max-w-full overflow-x-auto rounded-lg bg-[#F1F1F4] p-0.5"
        role="group"
        aria-label="Show"
      >
        {FILTERS.filter((f) => f.id === "all" || counts[f.id] > 0).map((f) => (
          <button
            key={f.id}
            type="button"
            aria-pressed={filter === f.id}
            onClick={() => setFilter(f.id)}
            className="flex h-8 shrink-0 items-center gap-1.5 rounded-md px-3 text-[13px] font-medium whitespace-nowrap text-muted transition aria-pressed:bg-white aria-pressed:text-ink aria-pressed:shadow-[0_1px_2px_rgba(28,27,34,.08)] focus-visible:outline-2 focus-visible:outline-violet"
          >
            {f.dot && <span className={`size-1.5 rounded-full ${f.dot}`} aria-hidden="true" />}
            {f.label}
            <span className="num text-faint">{counts[f.id]}</span>
          </button>
        ))}
      </div>

      <section className="mt-3 overflow-hidden rounded-2xl border border-line bg-white shadow-[0_1px_2px_rgba(28,27,34,0.04)]">
        <div className="hidden grid-cols-[minmax(0,1fr)_180px_120px] border-b border-line px-5 py-2.5 text-[13px] text-muted md:grid">
          <span>Document</span>
          <span>Status</span>
          <span>Added</span>
        </div>

        {documents.length === 0 ? (
          <EmptyState />
        ) : (
          <ul className="divide-y divide-line">
            {shown.map((doc) => (
              <Row key={doc.id} doc={doc} />
            ))}
          </ul>
        )}

        <p className="num border-t border-line px-5 py-3 text-[13px] text-faint">
          {documents.length} {documents.length === 1 ? "document" : "documents"}
        </p>
      </section>
    </>
  );
}

function Row({ doc }: { doc: Document }) {
  const group = statusGroup(doc);
  return (
    <li className="px-4 py-3.5 md:grid md:grid-cols-[minmax(0,1fr)_180px_120px] md:items-center md:px-5">
      <div className="flex min-w-0 items-center gap-3">
        <FileBadge label={fileKind(doc).short} />
        <div className="min-w-0">
          <p className="truncate text-[14px] font-medium">{doc.title}</p>
          {group === "attention" && doc.error ? (
            <p className="text-[13px] text-coral">{doc.error}</p>
          ) : (
            <p className="text-[13px] text-muted">{metaLine(doc)}</p>
          )}
        </div>
      </div>
      {/* On phones, status and date share one quiet line, lined up under the title.
          On wide screens "contents" lets them fill the Status and Added columns. */}
      <div className="mt-1.5 flex items-center gap-3 pl-[42px] md:contents">
        <Status group={group} />
        <span className="text-[13px] text-muted">
          <time dateTime={doc.created_at}>{formatAdded(doc.created_at)}</time>
        </span>
      </div>
    </li>
  );
}

function Status({ group }: { group: StatusGroup }) {
  if (group === "ready") {
    return (
      <span className="flex items-center gap-1.5 text-[13px] text-muted">
        <CircleCheck size={15} className="text-mint" aria-hidden="true" />
        Ready
      </span>
    );
  }
  if (group === "reading") {
    return (
      <span className="flex items-center gap-1.5 text-[13px] font-medium text-amber">
        <LoaderCircle size={15} className="animate-spin motion-reduce:animate-none" aria-hidden="true" />
        Reading
      </span>
    );
  }
  return (
    <span className="inline-flex w-fit items-center gap-1.5 rounded-md bg-coral-soft px-2 py-0.5 text-[13px] font-medium text-coral">
      <TriangleAlert size={14} aria-hidden="true" />
      Needs attention
    </span>
  );
}

/** A small page outline with the file type on it, like the designs. */
function FileBadge({ label }: { label: string }) {
  return (
    <span aria-hidden="true" className="relative h-9 w-[30px] shrink-0 rounded-[5px] border border-line-strong bg-white">
      <span className="absolute right-[-5px] bottom-[5px] rounded-[3px] bg-ink px-1 py-px text-[8.5px] leading-tight font-semibold tracking-wide text-white">
        {label}
      </span>
    </span>
  );
}

function EmptyState() {
  return (
    <div className="flex flex-col items-center px-6 py-16 text-center">
      <div aria-hidden="true" className="relative h-16 w-20">
        <span className="absolute top-2 left-1 h-14 w-12 -rotate-6 rounded-md border border-line bg-[#FAFAFB]" />
        <span className="absolute top-2 right-1 h-14 w-12 rotate-6 rounded-md border border-line bg-[#FAFAFB]" />
        <span className="absolute top-0 left-4 flex h-15 w-12 flex-col gap-1.5 rounded-md border border-violet-line bg-white p-2 shadow-[0_2px_6px_rgba(110,86,207,.12)]">
          <span className="h-1 w-6 rounded bg-violet-line" />
          <span className="h-1 w-8 rounded bg-[#EDEDF1]" />
          <span className="h-1 w-7 rounded bg-[#EDEDF1]" />
        </span>
      </div>
      <h2 className="mt-5 text-[16px] font-semibold">Add your first document</h2>
      <p className="mt-1.5 max-w-[380px] text-[14px] text-muted">
        Citadel answers questions from your policies, guides and FAQs, and cites the exact page each
        answer comes from.
      </p>
      <Link href="?upload=1" scroll={false} className={buttonClass("primary", "mt-5")}>
        <Plus size={16} aria-hidden="true" />
        Add documents
      </Link>
    </div>
  );
}