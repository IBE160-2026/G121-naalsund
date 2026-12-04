"use client";

import { useQuery } from "@tanstack/react-query";

import { type AnalysisView, apiGet, queryKeys } from "@/shared/api";

/** Poll about once a second while the analysis is queued or running; never otherwise. */
export const POLL_MS = 1000;

export function pollInterval(data: AnalysisView | undefined): number | false {
  return data?.status === "queued" || data?.status === "running" ? POLL_MS : false;
}

/**
 * One analysis from `GET /api/analyses/{id}` (AR-16). Polls until a terminal status; a failed poll
 * keeps the last data (TanStack keeps `data` on error) and the interval keeps running.
 */
export function useAnalysis(analysisId: string) {
  return useQuery({
    queryKey: queryKeys.analysis(analysisId),
    queryFn: ({ signal }) => apiGet("/api/analyses/{analysis_id}", { params: { analysis_id: analysisId }, signal }),
    refetchInterval: (query) => pollInterval(query.state.data),
  });
}
