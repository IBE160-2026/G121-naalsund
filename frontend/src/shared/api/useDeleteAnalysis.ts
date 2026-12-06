"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiSend, isSignedOutError } from "./client";
import { queryKeys } from "./queryKeys";

export type DeleteAnalysisVars = {
  analysisId: string;
};

/**
 * Delete one analysis (Story 5.6): `DELETE /api/analyses/{id}`. Shared by the account page and the
 * swing library (both slices use it, so it lives here).
 *
 * On success the account list, the library list (and with it the rail), `/api/me` and the cached
 * analysis are invalidated; the mutation stays pending until they have refetched, so the sheet
 * closes onto the updated list. A signed-out 401 runs the app's usual sign-in redirect.
 */
export function useDeleteAnalysis() {
  const queryClient = useQueryClient();
  const mutation = useMutation({
    mutationFn: ({ analysisId }: DeleteAnalysisVars) =>
      apiSend("delete", "/api/analyses/{analysis_id}", { params: { analysis_id: analysisId } }),
    onSuccess: async (_data, vars) => {
      // A failed refetch is the list's own load failure, never a delete failure.
      await Promise.allSettled([
        queryClient.invalidateQueries({ queryKey: queryKeys.analyses }),
        queryClient.invalidateQueries({ queryKey: queryKeys.clips }),
        queryClient.invalidateQueries({ queryKey: queryKeys.me }),
        queryClient.invalidateQueries({ queryKey: queryKeys.analysis(vars.analysisId) }),
      ]);
    },
  });

  const signedOut = mutation.isError && isSignedOutError(mutation.error);
  return {
    /** Send the delete; `onSuccess` runs once the lists have refetched (the page closes its sheet). */
    deleteAnalysis: (vars: DeleteAnalysisVars, onSuccess?: () => void) => mutation.mutate(vars, { onSuccess }),
    /** In flight (or signed out and on the way to sign in): the sheet cannot be dismissed. */
    busy: mutation.isPending || signedOut,
    /** A failure that left the analysis in place (network, 5xx, 409, other 4xx). */
    failed: mutation.isError && !signedOut,
    /** Forget a previous result (the sheet opens fresh). */
    reset: () => mutation.reset(),
  };
}
