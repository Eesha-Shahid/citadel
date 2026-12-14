import "server-only";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import type { User } from "./auth";

// The Next.js server talks to FastAPI directly. The browser never sees this address.
const API_URL = process.env.API_URL ?? "http://localhost:8000";

export type Role = "owner" | "admin" | "member" | "viewer";

/** A workspace, plus your role in it. Matches OrgOut in the API. */
export type Org = {
  id: string;
  name: string;
  slug: string;
  role: Role;
};

/** Calls the API from the server, as the person who made this request. */
async function apiGet<T>(path: string): Promise<T> {
  // Pass the person's cookies along, so the API knows who's asking.
  const cookieHeader = (await cookies()).toString();
  const res = await fetch(`${API_URL}${path}`, {
    headers: { cookie: cookieHeader },
    cache: "no-store",
  });

  if (res.status === 401) redirect("/session-ended");
  if (!res.ok) throw new Error(`GET ${path} failed with ${res.status}`);
  return (await res.json()) as T;
}

export function getMe(): Promise<User> {
  return apiGet<User>("/auth/me");
}

export function getMyOrgs(): Promise<Org[]> {
  return apiGet<Org[]>("/orgs");
}