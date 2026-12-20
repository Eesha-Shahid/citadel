import { ChevronRight, Plus } from "lucide-react";
import Link from "next/link";
import { Suspense } from "react";

import { buttonClass } from "@/components/ui/button";
import { getDocuments, getOrg } from "@/lib/server-api";

import { DocumentList } from "./document-list";
import { UploadPanel } from "./upload-panel";

export default function DocumentsPage({
  params,
}: PageProps<"/w/[orgId]/documents">) {
  return (
    <Suspense fallback={<Loading />}>
      <Documents params={params} />
    </Suspense>
  );
}

async function Documents({
  params,
}: {
  params: PageProps<"/w/[orgId]/documents">["params"];
}) {
  const { orgId } = await params;
  // Both at once. getOrg reuses the workspace list the sidebar already fetched.
  const [org, documents] = await Promise.all([
    getOrg(orgId),
    getDocuments(orgId),
  ]);

  return (
    <>
      <div className="hidden h-11 items-center gap-1.5 border-b border-line bg-white px-5 text-[13px] md:flex">
        <span className="text-muted">{org.name}</span>
        <ChevronRight size={13} className="text-faint" aria-hidden="true" />
        <span className="font-medium">Documents</span>
      </div>

      <main className="mx-auto w-full max-w-[976px] px-4 py-7 md:px-10 md:py-9">
        <div className="flex items-start gap-4">
          <div className="min-w-0 flex-1">
            <h1 className="text-[22px] leading-tight font-semibold tracking-[-0.01em]">
              Documents
            </h1>
            <p className="mt-1 text-[14px] text-muted">
              The only sources Citadel answers from.
            </p>
          </div>
          <Link
            href="?upload=1"
            scroll={false}
            className={buttonClass("primary", "shrink-0")}
          >
            <Plus size={16} aria-hidden="true" />
            Add documents
          </Link>
        </div>

        <DocumentList
          orgId={orgId}
          documents={documents}
          canRetry={org.role !== "viewer"}
        />
        <UploadPanel orgId={orgId} orgName={org.name} />
      </main>
    </>
  );
}

function Loading() {
  return (
    <main
      aria-busy="true"
      aria-label="Loading documents"
      className="mx-auto w-full max-w-[976px] animate-pulse px-4 py-7 md:px-10 md:py-20"
    >
      <span className="block h-6 w-40 rounded bg-[#EDEDF1]" />
      <span className="mt-2 block h-4 w-64 rounded bg-[#F3F3F6]" />
      <span className="mt-7 block h-64 rounded-2xl border border-line bg-white" />
    </main>
  );
}
