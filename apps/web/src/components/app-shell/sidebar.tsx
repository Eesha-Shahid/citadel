import { ChevronsUpDown, FileText, Menu } from "lucide-react";
import Link from "next/link";

import { SignOutButton } from "@/components/sign-out-button";
import { getMe, getOrg, type Role } from "@/lib/server-api";

const ROLE_LABEL: Record<Role, string> = {
  owner: "Owner",
  admin: "Admin",
  member: "Member",
  viewer: "Viewer",
};

/** Only what exists today. Search, Ask, Members and the rest arrive with their features. */
function nav(orgId: string) {
  return [{ href: `/w/${orgId}/documents`, label: "Documents", icon: FileText }];
}

/** The left rail on wide screens, and a slim top bar with a menu on phones. */
export async function Sidebar({ orgId }: { orgId: string }) {
  const [org, me] = await Promise.all([getOrg(orgId), getMe()]);
  const links = nav(orgId);

  return (
    <>
      {/* Wide screens: the 240px rail */}
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-line bg-rail px-3 py-3 md:flex">
        <Link
          href="/"
          className="flex h-10 items-center gap-2.5 rounded-lg px-2 transition hover:bg-white/70 focus-visible:outline-2 focus-visible:outline-violet"
          title="All workspaces"
        >
          <span className="flex size-6 items-center justify-center rounded-md bg-ink text-[11px] font-semibold text-white">
            {org.name.charAt(0).toUpperCase()}
          </span>
          <span className="min-w-0 flex-1 truncate text-[14px] font-medium">{org.name}</span>
          <ChevronsUpDown size={14} className="text-faint" aria-hidden="true" />
        </Link>

        <nav aria-label="Workspace" className="mt-4 space-y-0.5">
          {links.map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current="page"
              className="flex h-9 items-center gap-2.5 rounded-lg border border-line bg-white px-2.5 text-[14px] font-medium shadow-[0_1px_1px_rgba(28,27,34,.03)] focus-visible:outline-2 focus-visible:outline-violet"
            >
              <Icon size={16} className="text-violet" aria-hidden="true" />
              {label}
            </Link>
          ))}
        </nav>

        <div className="mt-auto flex items-center gap-2.5 border-t border-line px-1 pt-3">
          <Avatar name={me.name} />
          <span className="min-w-0 flex-1">
            <span className="block truncate text-[13.5px] font-medium">{me.name}</span>
            <span className="block text-[12px] text-faint">{ROLE_LABEL[org.role]}</span>
          </span>
          <SignOutButton compact />
        </div>
      </aside>

      {/* Phones: one bar with the workspace and a menu holding the same links */}
      <header className="sticky top-0 z-20 flex h-14 items-center gap-2.5 border-b border-line bg-white px-4 md:hidden">
        <span className="flex size-6 items-center justify-center rounded-md bg-ink text-[11px] font-semibold text-white">
          {org.name.charAt(0).toUpperCase()}
        </span>
        <span className="min-w-0 flex-1 truncate text-[14px] font-medium">{org.name}</span>
        <details className="group relative">
          <summary
            aria-label="Menu"
            className="flex size-11 cursor-pointer list-none items-center justify-center rounded-lg text-muted hover:bg-rail [&::-webkit-details-marker]:hidden"
          >
            <Menu size={18} aria-hidden="true" />
          </summary>
          <div className="absolute right-0 mt-1 w-56 rounded-xl border border-line bg-white p-1.5 shadow-float">
            {links.map(({ href, label, icon: Icon }) => (
              <Link
                key={href}
                href={href}
                className="flex h-11 items-center gap-2.5 rounded-lg px-2.5 text-[14px] hover:bg-rail"
              >
                <Icon size={16} className="text-violet" aria-hidden="true" />
                {label}
              </Link>
            ))}
            <Link href="/" className="flex h-11 items-center rounded-lg px-2.5 text-[14px] hover:bg-rail">
              All workspaces
            </Link>
            <div className="mt-1 flex items-center gap-2.5 border-t border-line px-2.5 pt-2">
              <Avatar name={me.name} />
              <span className="min-w-0 flex-1 truncate text-[13.5px]">{me.name}</span>
              <SignOutButton compact />
            </div>
          </div>
        </details>
      </header>
    </>
  );
}

export function SidebarSkeleton() {
  return (
    <aside
      aria-hidden="true"
      className="sticky top-0 hidden h-screen w-60 shrink-0 animate-pulse flex-col border-r border-line bg-rail px-3 py-3 md:flex"
    >
      <span className="h-10 rounded-lg bg-[#EDEDF1]" />
      <span className="mt-4 h-9 rounded-lg bg-[#EDEDF1]" />
    </aside>
  );
}

function Avatar({ name }: { name: string }) {
  const initials = name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");
  return (
    <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-violet text-[12px] font-medium text-white">
      {initials}
    </span>
  );
}
