import { Suspense } from "react";

import { SignOutButton } from "@/components/sign-out-button";
import { getMe, getMyOrgs, type Role } from "@/lib/server-api";
import { ChevronRight } from "lucide-react";
import Link from "next/link";

export default function Home() {
  return (
    <main className="mx-auto w-full max-w-[640px] px-6 py-16">
      <Suspense fallback={<Loading />}>
        <Welcome />
      </Suspense>
    </main>
  );
}

/** Fetches who you are on the server, so the page arrives already filled in. */
async function Welcome() {
  // Both requests run at the same time, not one after the other.
  const [me, orgs] = await Promise.all([getMe(), getMyOrgs()]);

  return (
    <div>
      <div className="flex items-start gap-4">
        <span className="flex size-11 items-center justify-center rounded-full bg-violet text-[14px] font-[480] text-white">
          {initials(me.name)}
        </span>
        <div className="min-w-0 flex-1">
          <h1 className="text-[20px] leading-[1.25] font-semibold tracking-[-0.02em]">
            Welcome, {me.name.split(" ")[0]}
          </h1>
          <p className="mt-1 text-[13px] text-muted">Signed in as {me.email}</p>
        </div>
        <SignOutButton />
      </div>

      <section className="mt-8 rounded-2xl border border-line bg-white shadow-[0_1px_2px_rgba(28,27,34,0.04)]">
        <h2 className="border-b border-[#F3F3F6] px-5 py-3.5 text-[13px] font-semibold">Your workspaces</h2>
        {orgs.length === 0 && (
          <p className="px-5 py-6 text-[13.5px] text-muted">
            You&apos;re not in any workspace yet. Ask a teammate to invite you.
          </p>
        )}
        <ul className="divide-y divide-[#F3F3F6]">
          {orgs.map((org) => (
            <li key={org.id}>
              <Link
                href={`/w/${org.id}/documents`}
                className="flex items-center gap-3 px-5 py-3 transition hover:bg-[#FAFAFB] focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-violet"
              >
                <span className="flex size-8 items-center justify-center rounded-lg bg-ink text-[12px] font-semibold text-white">
                  {org.name.charAt(0).toUpperCase()}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[13.5px] font-[480]">{org.name}</span>
                  <span className="block text-[12px] text-faint">citadel.app/{org.slug}</span>
                </span>
                <span className={`rounded-md px-2 py-0.5 text-[11.5px] font-[480] ${ROLE_STYLE[org.role]}`}>
                  {ROLE_LABEL[org.role]}
                </span>
                <ChevronRight size={15} className="text-faint" aria-hidden="true" />
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function Loading() {
  return (
    <div aria-busy="true" aria-label="Loading your account" className="animate-pulse">
      <div className="flex items-center gap-4">
        <span className="size-11 rounded-full bg-[#EFEFF3]" />
        <span className="space-y-2">
          <span className="block h-4 w-40 rounded bg-[#EFEFF3]" />
          <span className="block h-3 w-56 rounded bg-[#F3F3F6]" />
        </span>
      </div>
      <div className="mt-8 h-32 rounded-2xl border border-line bg-white" />
    </div>
  );
}

function initials(name: string): string {
  return name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");
}

const ROLE_LABEL: Record<Role, string> = { owner: "Owner", admin: "Admin", member: "Member", viewer: "Viewer" };
const ROLE_STYLE: Record<Role, string> = {
  owner: "bg-violet-soft text-violet-deep",
  admin: "bg-violet-soft text-violet-deep",
  member: "bg-[#F3F3F6] text-muted",
  viewer: "bg-[#F3F3F6] text-muted",
};