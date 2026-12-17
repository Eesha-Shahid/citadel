import Link from "next/link";

/** Shown for any page that doesn't exist, including workspaces you're not in. */
export default function NotFound() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center px-6 text-center">
      <p className="text-[13px] font-medium text-violet">Not found</p>
      <h1 className="mt-2 text-[22px] leading-tight font-semibold tracking-[-0.01em]">
        This page doesn&apos;t exist, or you don&apos;t have access to it
      </h1>
      <p className="mt-2 max-w-[420px] text-[14px] text-muted">
        If someone sent you a link to a workspace, ask them to invite you first.
      </p>
      <Link
        href="/"
        className="mt-6 inline-flex h-9 items-center rounded-lg border border-line bg-white px-3.5 text-[13.5px] font-medium hover:border-line-strong focus-visible:outline-2 focus-visible:outline-violet"
      >
        Go to your workspaces
      </Link>
    </main>
  );
}
