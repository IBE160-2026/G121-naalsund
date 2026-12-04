"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useEffect, useRef } from "react";

import { apiSend, isSignedOutError } from "@/shared/api";

/** Where the player lands once the account is gone: the landing page, signed out (UX-DR41). */
export const AFTER_DELETE = "/";

/**
 * Delete my account (FR-3): `DELETE /api/me`, then leave for `/` and clear the query cache.
 *
 * A signed-out 401 runs the app's usual sign-in redirect (default `authRedirect`): a 401 does not
 * prove the account is gone. Same order as `useSignOut`: leave `(app)` first, clear the cache when
 * the page unmounts, so the mounted `/api/me` query never refetches into `/signin?next=…`.
 */
export function useDeleteAccount() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const leaving = useRef(false);

  useEffect(
    () => () => {
      if (leaving.current) queryClient.clear();
    },
    [queryClient],
  );

  const mutation = useMutation({
    mutationFn: () => apiSend("delete", "/api/me"),
    onSuccess: () => {
      leaving.current = true;
      router.replace(AFTER_DELETE);
    },
  });

  const signedOut = mutation.isError && isSignedOutError(mutation.error);
  return {
    deleteAccount: () => mutation.mutate(),
    /** In flight, done and on the way to `/`, or signed out and on the way to sign in. */
    busy: mutation.isPending || mutation.isSuccess || signedOut,
    /** A failure that left the account in place (network, 5xx, other 4xx). A signed-out 401 is
     * handled by the sign-in redirect instead. */
    failed: mutation.isError && !signedOut,
    /** Forget a previous failure (the sheet opens fresh). */
    reset: () => mutation.reset(),
  };
}
