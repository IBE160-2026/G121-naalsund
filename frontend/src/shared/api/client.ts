// The one way the frontend talks to the backend (AR-24): same-origin `/api`, cookies sent
// with `credentials: "same-origin"`, the CSRF header on every non-GET/HEAD request, types
// from the generated `schema.d.ts`, and the error envelope turned into a typed `ApiError`.
import type { components, paths } from "./schema";

export type ErrorCode = components["schemas"]["ErrorCode"];
/** Codes the client can throw: the backend's list plus `unknown_error` for a non-envelope body. */
export type ClientErrorCode = ErrorCode | "unknown_error";

export const CSRF_HEADER = "X-Requested-With";
export const CSRF_VALUE = "aicoach";

export class ApiError extends Error {
  readonly status: number;
  readonly code: ClientErrorCode;

  constructor(status: number, code: ClientErrorCode, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

export type HttpMethod = "GET" | "HEAD" | "POST" | "PUT" | "PATCH" | "DELETE";
type SendMethod = "post" | "put" | "patch" | "delete";

type PathsWith<M extends string> = {
  [P in keyof paths]: paths[P] extends Record<M, object> ? P : never;
}[keyof paths];

type SuccessBody<Op> = Op extends { responses: infer R }
  ?
      | (R extends { 200: { content: { "application/json": infer T } } } ? T : never)
      | (R extends { 201: { content: { "application/json": infer T } } } ? T : never)
      | (R extends { 204: unknown } ? undefined : never)
  : never;

type RequestBody<Op> = Op extends {
  requestBody: { content: { "application/json": infer B } };
}
  ? B
  : Op extends { requestBody?: { content: { "application/json": infer B } } }
    ? B | undefined
    : undefined;

export type PathParams = Record<string, string | number>;
export type QueryParams = Record<string, string | number | boolean | undefined>;

export interface RequestOptions {
  /** Values for `{name}` segments in the path. */
  params?: PathParams;
  /** Query-string values, appended with `URLSearchParams` after the path is filled; `undefined`
   * values are left out. */
  query?: QueryParams;
  body?: unknown;
  signal?: AbortSignal;
  /**
   * Whether a `401 not_authenticated` / `401 session_invalid` answer runs the registered
   * unauthorized handler (clear the cache, go to sign in). Default true; the public auth pages
   * pass false for their `/api/me` check.
   */
  authRedirect?: boolean;
}

/** Codes that mean "this browser is not signed in (any more)" (AR-28). */
const SIGNED_OUT_CODES: ReadonlySet<ClientErrorCode> = new Set<ClientErrorCode>(["not_authenticated", "session_invalid"]);

let unauthorizedHandler: (() => void) | null = null;

/**
 * Register what happens when any request answers 401 `not_authenticated` or `session_invalid`
 * (the composition root registers: clear the query cache, go to `/signin?next=…`). Pass null to
 * unregister. `invalid_credentials` (a failed sign-in) never runs it.
 */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

/** Runs the registered unauthorized handler (internal: the upload helper in this folder uses it). */
export function runUnauthorizedHandler(): void {
  unauthorizedHandler?.();
}

/** True when `error` is a 401 that means the browser is signed out. */
export function isSignedOutError(error: unknown): error is ApiError {
  return error instanceof ApiError && error.status === 401 && SIGNED_OUT_CODES.has(error.code);
}

function fillPath(path: string, params?: PathParams): string {
  const filled = path.replace(/\{(\w+)\}/g, (_, name: string) => {
    const value = params?.[name];
    if (value === undefined) throw new Error(`Missing path parameter "${name}" for ${path}`);
    const text = String(value);
    // encodeURIComponent leaves "." and ".." as they are; fetch would resolve them.
    if (text === "." || text === "..") throw new Error(`Invalid path parameter "${name}" for ${path}`);
    return encodeURIComponent(text);
  });
  // No dot segments (also percent-encoded ones, which URL parsing resolves too), and still under /api/.
  const pathname = filled.split(/[?#]/, 1)[0];
  const dotSegment = pathname
    .split(/[/\\]/) // URL parsing treats "\" like "/"
    .some((segment) => /^(\.|%2e){1,2}$/i.test(segment));
  if (dotSegment || !filled.startsWith("/api/")) throw new Error(`Not an API path: ${filled}`);
  return filled;
}

/** The filled path with `query` appended as a URL-encoded query string (none when empty). */
function withQuery(path: string, query?: QueryParams): string {
  if (query === undefined) return path;
  const search = new URLSearchParams();
  for (const [name, value] of Object.entries(query)) {
    if (value !== undefined) search.append(name, String(value));
  }
  const text = search.toString();
  return text ? `${path}?${text}` : path;
}

/** True when `body` is the error envelope `{"error": {"code", "message"}}`. */
export function isEnvelope(body: unknown): body is { error: { code: ErrorCode; message: string } } {
  if (typeof body !== "object" || body === null || !("error" in body)) return false;
  const error = (body as { error: unknown }).error;
  return (
    typeof error === "object" &&
    error !== null &&
    typeof (error as { code?: unknown }).code === "string" &&
    typeof (error as { message?: unknown }).message === "string"
  );
}

async function toApiError(response: Response): Promise<ApiError> {
  let body: unknown = undefined;
  try {
    body = JSON.parse(await response.text());
  } catch {
    // Not JSON (e.g. a proxy's HTML error page): falls through to unknown_error.
  }
  if (isEnvelope(body)) return new ApiError(response.status, body.error.code, body.error.message);
  return new ApiError(response.status, "unknown_error", `Request failed with status ${response.status}.`);
}

/**
 * Low-level request: prefer the typed `apiGet` / `apiSend`. Only same-origin `/api` paths.
 */
export async function apiRequest<T>(method: HttpMethod, path: string, options: RequestOptions = {}): Promise<T> {
  if (!path.startsWith("/api/")) throw new Error(`Not an API path: ${path}`);
  const headers: Record<string, string> = { Accept: "application/json" };
  if (method !== "GET" && method !== "HEAD") headers[CSRF_HEADER] = CSRF_VALUE;
  let body: string | undefined;
  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.body);
  }
  const response = await fetch(withQuery(fillPath(path, options.params), options.query), {
    method,
    headers,
    body,
    credentials: "same-origin",
    signal: options.signal,
  });
  if (!response.ok) {
    const error = await toApiError(response);
    if (options.authRedirect !== false && isSignedOutError(error)) runUnauthorizedHandler();
    throw error;
  }
  if (response.status === 204 || method === "HEAD") return undefined as T;
  const text = await response.text();
  if (!text) return undefined as T;
  try {
    return JSON.parse(text) as T;
  } catch {
    throw new ApiError(response.status, "unknown_error", `Response with status ${response.status} is not JSON.`);
  }
}

/** Typed GET of a path in the API contract. */
export function apiGet<P extends PathsWith<"get">>(
  path: P,
  options: Omit<RequestOptions, "body"> = {},
): Promise<SuccessBody<paths[P]["get"]>> {
  return apiRequest("GET", path, options);
}

/** Typed POST/PUT/PATCH/DELETE of a path in the API contract; sends the CSRF header. */
export function apiSend<M extends SendMethod, P extends PathsWith<M>>(
  method: M,
  path: P,
  options: Omit<RequestOptions, "body"> & { body?: RequestBody<paths[P][M]> } = {},
): Promise<SuccessBody<paths[P][M]>> {
  return apiRequest(method.toUpperCase() as HttpMethod, path, options);
}
