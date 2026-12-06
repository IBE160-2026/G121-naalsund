"use client";

import { useQuery } from "@tanstack/react-query";

import { type AnalysisListOut, apiGet, queryKeys } from "@/shared/api";

/** Poll about every 2 s while an analysis is still queued or running. */
export const ANALYSES_POLL_MS = 2000;

export function analysesPollInterval(data: AnalysisListOut | undefined): number | false {
  const busy = data?.rows.some((row) => row.status === "queued" || row.status === "running") ?? false;
  return busy ? ANALYSES_POLL_MS : false;
}

/** The player's analyses from `GET /api/analyses` (newest first), for "Your analyses" on `/account`. */
export function useAnalyses() {
  return useQuery({
    queryKey: queryKeys.analyses,
    queryFn: ({ signal }) => apiGet("/api/analyses", { signal }),
    refetchInterval: (query) => analysesPollInterval(query.state.data),
  });
}
