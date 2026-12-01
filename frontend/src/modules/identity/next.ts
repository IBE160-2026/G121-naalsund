// Where to go after signing in (UX-DR45, AR-28).

/** The landing after sign-in or sign-up when there is no (safe) `next`. */
export const AFTER_AUTH = "/swing/new";

/**
 * `next` only when it is a same-origin path: a string that starts with `/` whose second
 * character is neither `/` nor `\` (both would make a protocol-relative URL). Otherwise
 * `/swing/new`.
 */
export function safeNext(next: unknown): string {
  if (typeof next !== "string") return AFTER_AUTH;
  // The URL parser strips tab/newline, so "/\t/evil.com" would become "//evil.com".
  if (/[\u0000-\u001F\u007F]/.test(next)) return AFTER_AUTH;
  if (!next.startsWith("/")) return AFTER_AUTH;
  if (next[1] === "/" || next[1] === "\\") return AFTER_AUTH;
  return next;
}

/** `/signin?next=<path + query, encoded>` for a protected location the visitor asked for. */
export function signinHref(pathAndSearch: string): string {
  return `/signin?next=${encodeURIComponent(pathAndSearch)}`;
}
