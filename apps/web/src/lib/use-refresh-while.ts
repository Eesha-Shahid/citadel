"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

/**
 * While `active` is true, asks the server for fresh data every few seconds.
 *
 * This is "polling": simple, and good enough when a few documents are being
 * read. It stops as soon as nothing is waiting, and it pauses while the tab is
 * hidden, so a forgotten tab doesn't keep calling the API all day.
 */
export function useRefreshWhile(active: boolean, intervalMs = 3000) {
  const router = useRouter();

  useEffect(() => {
    if (!active) return;

    function refreshIfVisible() {
      if (document.visibilityState === "visible") router.refresh();
    }

    const timer = setInterval(refreshIfVisible, intervalMs);
    // Coming back to the tab: catch up straight away instead of waiting.
    document.addEventListener("visibilitychange", refreshIfVisible);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", refreshIfVisible);
    };
  }, [active, intervalMs, router]);
}