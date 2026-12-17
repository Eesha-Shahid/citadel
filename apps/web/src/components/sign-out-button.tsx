"use client";

import { LogOut } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";

import { Button } from "@/components/ui/button";
import { logout } from "@/lib/auth";

/** `compact` shows just an icon, for tight spots like the sidebar. */
export function SignOutButton({ compact = false }: { compact?: boolean }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [failed, setFailed] = useState(false);

  function signOut() {
    setFailed(false);
    startTransition(async () => {
      try {
        await logout();
      } catch {
        setFailed(true);
        return;
      }
      router.push("/login");
      router.refresh();
    });
  }

  if (compact) {
    return (
      <button
        type="button"
        onClick={signOut}
        disabled={pending}
        aria-label={failed ? "Couldn't sign out. Try again" : "Sign out"}
        title={failed ? "Couldn't sign out. Try again" : "Sign out"}
        className={`flex size-9 items-center justify-center rounded-lg transition hover:bg-white focus-visible:outline-2 focus-visible:outline-violet disabled:opacity-60 ${failed ? "text-coral" : "text-muted"}`}
      >
        {pending ? (
          <span className="size-3.5 animate-spin rounded-full border-2 border-current border-r-transparent" />
        ) : (
          <LogOut size={15} aria-hidden="true" />
        )}
      </button>
    );
  }

  return (
    <div className="flex flex-col items-end gap-1.5">
      <Button variant="secondary" onClick={signOut} loading={pending}>
        {!pending && <LogOut size={14} aria-hidden="true" />}
        {pending ? "Signing out" : "Sign out"}
      </Button>
      {failed && (
        <p role="alert" className="text-[12px] text-coral">
          Couldn&apos;t sign out. Check your connection and try again.
        </p>
      )}
    </div>
  );
}