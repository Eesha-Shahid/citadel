import { NextResponse, type NextRequest } from "next/server";

/**
 * The API rejected the session cookie (for example, it was signed with an old key).
 * Delete it and go to sign in. Without this, the guard would keep seeing a
 * "fresh" cookie and the app would bounce between pages forever.
 */
export function GET(request: NextRequest) {
  const response = NextResponse.redirect(new URL("/login", request.url));
  response.cookies.delete("citadel_session");
  return response;
}