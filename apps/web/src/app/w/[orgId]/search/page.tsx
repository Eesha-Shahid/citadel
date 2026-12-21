import { ChevronRight, Plus } from "lucide-react";
import Link from "next/link";
import { Suspense } from "react";

import { buttonClass } from "@/components/ui/button";
import { getDocuments, getOrg } from "@/lib/server-api";

import { SearchPanel } from "./search-panel";

export default function SearchPage({ params }: PageProps<"/w/[orgId]/search">) {
  return (
    <Suspense fallback={<Loading />}>
      <Search params={params} />
    </Suspense>
  );
}

async function Search({
  params,
}: {
  params: PageProps<"/w/[orgId]/search">["params"];
}) {
  const { orgId } = await params;
  const [org, documents] = await Promise.all([
    getOrg(orgId),
    getDocuments(orgId),
  ]);
  const ready = documents.filter((d) => d.status === "ready").length;

  return (
    <>
      <div className="hidden h-11 items-center gap-1.5 border-b border-line bg-white px-5 text-[13px] md:flex">
        <span className="text-muted">{org.name}</span>
        <ChevronRight size={13} className="text-faint" aria-hidden="true" />
        <span className="font-medium">Search</span>
      </div>

      <main className="mx-auto w-full max-w-[760px] px-4 py-7 md:px-10 md:py-9">
        <h1 className="text-[22px] leading-tight font-semibold tracking-[-0.01em]">
          Search
        </h1>
        <p className="mt-1 text-[14px] text-muted">
          Find the passages in your documents that match a question.
        </p>

        {ready === 0 ? (
          <NothingToSearch orgId={orgId} reading={documents.length > 0} />
        ) : (
          <SearchPanel orgId={orgId} documentCount={ready} />
        )}
      </main>
    </>
  );
}

/** No document is ready yet, so a search box would only ever say "no results". */
function NothingToSearch({
  orgId,
  reading,
}: {
  orgId: string;
  reading: boolean;
}) {
  return (
    <section className="mt-6 flex flex-col items-center rounded-2xl border border-line bg-white px-6 py-14 text-center">
      <h2 className="text-[16px] font-semibold">
        {reading
          ? "Your documents are still being read"
          : "Nothing to search yet"}
      </h2>
      <p className="mt-1.5 max-w-[380px] text-[14px] text-muted">
        {reading
          ? "Search works as soon as the first one is ready. It usually takes under a minute."
          : "Add policies, guides or FAQs, and you can search them here a minute later."}
      </p>
      <Link
        href={`/w/${orgId}/documents${reading ? "" : "?upload=1"}`}
        className={buttonClass(reading ? "secondary" : "primary", "mt-5")}
      >
        {reading ? (
          "See documents"
        ) : (
          <>
            <Plus size={16} aria-hidden="true" />
            Add documents
          </>
        )}
      </Link>
    </section>
  );
}

function Loading() {
  return (
    <main
      aria-busy="true"
      aria-label="Loading search"
      className="mx-auto w-full max-w-[760px] animate-pulse px-4 py-7 md:px-10 md:py-20"
    >
      <span className="block h-6 w-32 rounded bg-[#EDEDF1]" />
      <span className="mt-2 block h-4 w-72 rounded bg-[#F3F3F6]" />
      <span className="mt-7 block h-9 rounded-lg border border-line bg-white" />
    </main>
  );
}