"use client";

import { useQuery } from "@tanstack/react-query";

import { apiGet, queryKeys } from "@/shared/api";

/**
 * Two of the player's analyses side by side from `GET /api/analyses/compare` (Story 7.2). A missing
 * `a`/`b` is left out of the query string, so the server answers `422 validation_error`.
 */
export function useCompare(a: string | null, b: string | null) {
  return useQuery({
    queryKey: queryKeys.compare(a ?? "", b ?? ""),
    queryFn: ({ signal }) =>
      apiGet("/api/analyses/compare", { query: { a: a ?? undefined, b: b ?? undefined }, signal }),
  });
}
