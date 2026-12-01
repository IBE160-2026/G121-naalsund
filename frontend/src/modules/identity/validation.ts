// Client checks that mirror the server's sign-up rules (backend identity.service / core.security).

export const EMAIL_MAX_CHARS = 254;
export const PASSWORD_MIN_BYTES = 8;
export const PASSWORD_MAX_BYTES = 72;

const LONE_SURROGATE = /[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/;

/** Trim, then lowercase (as the server stores it). */
export function normalizeEmail(raw: string): string {
  return raw.trim().toLowerCase();
}

/** One `@`, both parts non-empty, at most 254 characters after trimming. */
export function validateEmail(raw: string): boolean {
  const email = normalizeEmail(raw);
  if (!email || [...email].length > EMAIL_MAX_CHARS) return false;
  const parts = email.split("@");
  return parts.length === 2 && parts[0] !== "" && parts[1] !== "";
}

/** UTF-8 length in bytes, as bcrypt and the server count it. */
export function passwordByteLength(password: string): number {
  return new TextEncoder().encode(password).length;
}

export function validatePassword(password: string): boolean {
  if (LONE_SURROGATE.test(password)) return false; // the server cannot encode it either
  const length = passwordByteLength(password);
  return length >= PASSWORD_MIN_BYTES && length <= PASSWORD_MAX_BYTES;
}
