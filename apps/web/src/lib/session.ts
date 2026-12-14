/**
 * Says whether a session token looks unexpired, by reading the `exp` inside it.
 *
 * This does NOT check the signature, so it can be fooled by a fake token.
 * That's fine here: it only decides which page to show. The API checks the
 * signature on every request, so a fake token still can't read any data.
 */
export function isSessionFresh(token: string | undefined, now: number = Date.now()): boolean {
  if (!token) return false;
  const payload = token.split(".")[1];
  if (!payload) return false;
  try {
    // JWTs use base64url: "-" and "_" instead of "+" and "/".
    const claims = JSON.parse(atob(payload.replace(/-/g, "+").replace(/_/g, "/")));
    return typeof claims.exp === "number" && claims.exp * 1000 > now;
  } catch {
    return false;
  }
}