"use client";

import { useQuery } from "@tanstack/react-query";

import { apiGet } from "./client";
import { queryKeys } from "./queryKeys";
import type { components } from "./schema";

type AnalysisListOut = components["schemas"]["AnalysisListOut"];

/** Poll about every 2 s while an analysis is still queued or running. */
export const ANALYSES_POLL_MS = 2000;

export function analysesPollInterval(data: AnalysisListOut | undefined): number | false {
  const busy = data?.rows.some((row) => row.status === "queued" || row.status === "running") ?? false;
  return busy ? ANALYSES_POLL_MS : false;
}

/**
 * The player's analyses from `GET /api/analyses` (newest first, in the server's order), shared by
 * "Your analyses" on `/account` (Story 5.6) and `/history` (Story 7.1).
 */
export function useAnalyses() {
  return useQuery({
    queryKey: queryKeys.analyses,
    queryFn: ({ signal }) => apiGet("/api/analyses", { signal }),
    refetchInterval: (query) => analysesPollInterval(query.state.data),
  });
}
