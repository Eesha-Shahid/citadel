"use client";

import { useEffect, useState } from "react";

import { fetchHealth, type HealthStatus } from "@/lib/api";

const LABELS: Record<HealthStatus, string> = {
  checking: "Checking API…",
  online: "API online",
  offline: "API offline",
};

export function ApiStatus() {
  const [status, setStatus] = useState<HealthStatus>("checking");

  useEffect(() => {
    fetchHealth().then(setStatus);
  }, []);

  return (
    <p role="status" data-status={status} className="text-sm opacity-70">
      {LABELS[status]}
    </p>
  );
}
