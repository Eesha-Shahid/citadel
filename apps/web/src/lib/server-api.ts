import "server-only";

import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { cache } from "react";

import type { User } from "./auth";
import type { Document } from "./documents";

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
  // The API says 404 for workspaces you're not in, so we don't reveal they exist.
  if (res.status === 404) notFound();
  if (!res.ok) throw new Error(`GET ${path} failed with ${res.status}`);
  return (await res.json()) as T;
}

export const getMe = cache((): Promise<User> => apiGet<User>("/auth/me"));

// cache() means: within one page load, ask the API once. The sidebar and the
// page can both call getMyOrgs() without making two requests.
export const getMyOrgs = cache((): Promise<Org[]> => apiGet<Org[]>("/orgs"));

/** One of your workspaces, or the not-found page if you're not in it. */
export async function getOrg(orgId: string): Promise<Org> {
  const org = (await getMyOrgs()).find((o) => o.id === orgId);
  if (!org) notFound();
  return org;
}

export function getDocuments(orgId: string): Promise<Document[]> {
  return apiGet<Document[]>(`/orgs/${orgId}/documents`);
}