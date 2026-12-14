/**
 * Where to go after signing in. Only allows pages on our own site,
 * so a link like /login?next=https://evil.example can't send people away.
 */
export function safeNext(next: string | null | undefined, fallback = "/"): string {
  if (!next) return fallback;
  // Must be a path on this site: starts with one "/", not "//" or "/\" (both mean "another site").
  if (!next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) return fallback;
  // Going "back" to the sign-in pages would be pointless.
  if (next.startsWith("/login") || next.startsWith("/signup")) return fallback;
  return next;
}