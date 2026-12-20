import { Suspense } from "react";

import { Sidebar, SidebarSkeleton } from "@/components/app-shell/sidebar";

/** Every page inside a workspace gets the sidebar. */
export default function WorkspaceLayout({ children, params }: LayoutProps<"/w/[orgId]">) {
  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <Suspense fallback={<SidebarSkeleton />}>
        <SidebarFor params={params} />
      </Suspense>
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  );
}

async function SidebarFor({ params }: { params: LayoutProps<"/w/[orgId]">["params"] }) {
  const { orgId } = await params;
  return <Sidebar orgId={orgId} />;
}
