import { notFound } from "next/navigation";

import { ApiError } from "@/shared/api";

/**
 * For later slices (FR-2): call with a query/mutation error; when the API answered `404
 * not_found` (does not exist or is not yours) it renders the not-found view with HTTP 404
 * (Next's `notFound()` throws). Any other error returns, so the caller handles it.
 */
export function notFoundOnApi404(error: unknown): void {
  if (error instanceof ApiError && error.status === 404 && error.code === "not_found") notFound();
}
