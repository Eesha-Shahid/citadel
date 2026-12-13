export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type HealthStatus = "checking" | "online" | "offline";

export async function fetchHealth(baseUrl: string = API_URL): Promise<HealthStatus> {
  try {
    const res = await fetch(`${baseUrl}/health`, { cache: "no-store" });
    return res.ok ? "online" : "offline";
  } catch {
    return "offline";
  }
}
