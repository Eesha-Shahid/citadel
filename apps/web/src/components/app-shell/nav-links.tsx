"use client";

import { FileText, Search } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

/** The workspace's pages. Only what exists today; Ask, Members and the rest come later. */
function links(orgId: string) {
  return [
    { href: `/w/${orgId}/search`, label: "Search", icon: Search },
    { href: `/w/${orgId}/documents`, label: "Documents", icon: FileText },
  ];
}

/**
 * The sidebar's links. A small client component, because only the browser
 * knows which page is open, and the current one is drawn differently.
 */
export function NavLinks({
  orgId,
  variant,
}: {
  orgId: string;
  variant: "rail" | "menu";
}) {
  const pathname = usePathname();

  return links(orgId).map(({ href, label, icon: Icon }) => {
    const current = pathname === href || pathname.startsWith(`${href}/`);
    const look =
      variant === "menu"
        ? "h-11 hover:bg-rail"
        : current
          ? "h-9 border border-line bg-white font-medium shadow-[0_1px_1px_rgba(28,27,34,.03)]"
          : "h-9 border border-transparent text-muted hover:bg-white/70 hover:text-ink";
    return (
      <Link
        key={href}
        href={href}
        aria-current={current ? "page" : undefined}
        className={`flex items-center gap-2.5 rounded-lg px-2.5 text-[14px] focus-visible:outline-2 focus-visible:outline-violet ${look}`}
      >
        <Icon
          size={16}
          className={current || variant === "menu" ? "text-violet" : ""}
          aria-hidden="true"
        />
        {label}
      </Link>
    );
  });
}