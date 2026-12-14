import { NextResponse, type NextRequest } from "next/server";

import { isSessionFresh } from "@/lib/session";

const SESSION_COOKIE = "citadel_session";
const AUTH_PAGES = new Set(["/login", "/signup"]);
// Clears a session the API no longer accepts. It must always be reachable.
const SESSION_ENDED = "/session-ended";

/** Runs before every page. Sends people to the right place for their signed-in state. */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;

  if (pathname === SESSION_ENDED) return NextResponse.next();

  const token = request.cookies.get(SESSION_COOKIE)?.value;
  const signedIn = isSessionFresh(token);
  const onAuthPage = AUTH_PAGES.has(pathname);

  // Already signed in? No need to see the sign-in pages.
  if (signedIn && onAuthPage) {
    return NextResponse.redirect(new URL("/", request.url));
  }

  // Not signed in? Go to sign in, and remember where they were heading.
  if (!signedIn && !onAuthPage) {
    const login = new URL("/login", request.url);
    if (pathname !== "/") login.searchParams.set("next", pathname + search);
    const response = NextResponse.redirect(login);
    // An old or broken cookie is useless, so clear it.
    if (token) response.cookies.delete(SESSION_COOKIE);
    return response;
  }

  return NextResponse.next();
}

export const config = {
  // Every page, but not API calls, Next.js files or files like favicon.ico.
  matcher: ["/((?!api/|_next/|.*\\.[a-zA-Z0-9]+$).*)"],
};