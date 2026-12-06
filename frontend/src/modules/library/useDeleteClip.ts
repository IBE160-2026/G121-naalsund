"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiSend, isSignedOutError, queryKeys } from "@/shared/api";

export type DeleteClipVars = {
  clipId: string;
  /** The clip's analysis, when it has one (its cached result is invalidated too). */
  analysisId: string | null;
  /** true: keep the analysis (it becomes a "clip deleted" row); false: delete it with the clip. */
  keepAnalysis: boolean;
};

/**
 * Delete a clip (Story 5.5): `DELETE /api/clips/{id}?keep_analysis=…`.
 *
 * On success `onDeleted` runs first (the clip detail stops its clip query and leaves for
 * `/library`), then the library list, `/api/me`, the account's analysis list and the analysis
 * are invalidated; the mutation stays pending until the list has refetched, so the sheet closes
 * onto the updated list. A signed-out 401 runs the app's usual sign-in redirect (default
 * `authRedirect`).
 */
export function useDeleteClip(onDeleted?: (vars: DeleteClipVars) => void) {
  const queryClient = useQueryClient();
  const mutation = useMutation({
    mutationFn: ({ clipId, keepAnalysis }: DeleteClipVars) =>
      apiSend("delete", "/api/clips/{clip_id}", {
        params: { clip_id: clipId },
        query: { keep_analysis: keepAnalysis },
      }),
    onSuccess: async (_data, vars) => {
      onDeleted?.(vars);
      const invalidations = [
        queryClient.invalidateQueries({ queryKey: queryKeys.clips }),
        queryClient.invalidateQueries({ queryKey: queryKeys.me }),
        // The account's analysis list: a row's clip meta (or the row itself) changes (Story 5.6).
        queryClient.invalidateQueries({ queryKey: queryKeys.analyses }),
      ];
      if (vars.analysisId !== null) {
        invalidations.push(queryClient.invalidateQueries({ queryKey: queryKeys.analysis(vars.analysisId) }));
      }
      // A failed refetch is the list's own load failure, never a delete failure.
      await Promise.allSettled(invalidations);
    },
  });

  const signedOut = mutation.isError && isSignedOutError(mutation.error);
  return {
    /** Send the delete; `onSuccess` runs once the list has refetched (the list closes its sheet). */
    deleteClip: (vars: DeleteClipVars, onSuccess?: () => void) => mutation.mutate(vars, { onSuccess }),
    /** In flight (or signed out and on the way to sign in): the sheet cannot be dismissed. */
    busy: mutation.isPending || signedOut,
    /** A failure that left the clip in place (network, 5xx, 409, other 4xx). */
    failed: mutation.isError && !signedOut,
    /** Forget a previous result (the sheet opens fresh). */
    reset: () => mutation.reset(),
  };
}
