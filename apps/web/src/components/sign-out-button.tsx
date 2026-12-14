"use client";

import { LogOut } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";

import { Button } from "@/components/ui/button";
import { logout } from "@/lib/auth";

export function SignOutButton() {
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