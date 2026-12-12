"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, type AnalysisView, apiGet, apiSend, queryKeys } from "@/shared/api";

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

/** No answer from the backend: the fetch itself failed, or Caddy answered for a stopped backend. */
export function isNetworkError(error: unknown): boolean {
  return !(error instanceof ApiError) || [502, 503, 504].includes(error.status);
}

/** True for `409 retry_not_allowed`: the analysis is not failed any more, or its clip is gone. */
export function isRetryNotAllowed(error: unknown): boolean {
  return error instanceof ApiError && error.status === 409 && error.code === "retry_not_allowed";
}

/**
 * Re-run a failed analysis on its stored clip (`POST /api/analyses/{id}/retry`, Story 3.9). The
 * returned `queued` view replaces the cached one, so the step log resets and polling resumes through
 * `refetchInterval`; a GET still in flight is cancelled first so it cannot overwrite that view.
 * `onRetried` runs once the new view is in the cache (the failed outcome may be gone by then). On
 * `409 retry_not_allowed` the analysis is refetched to show the server's state.
 */
export function useRetryAnalysis(analysisId: string, onRetried?: () => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => apiSend("post", "/api/analyses/{analysis_id}/retry", { params: { analysis_id: analysisId } }),
    onSuccess: async (view) => {
      await queryClient.cancelQueries({ queryKey: queryKeys.analysis(analysisId) });
      queryClient.setQueryData(queryKeys.analysis(analysisId), view);
      onRetried?.();
    },
    onError: (error) => {
      if (isRetryNotAllowed(error)) void queryClient.invalidateQueries({ queryKey: queryKeys.analysis(analysisId) });
    },
  });
}
