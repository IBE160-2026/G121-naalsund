"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useEffect, useRef } from "react";

import { apiSend, isSignedOutError } from "@/shared/api";

/** Where a signed-out player lands (`[ASSUMPTION target]`; Story 1.7 turns `/` into the landing page). */
export const AFTER_SIGN_OUT = "/";

/**
 * Sign out (FR-1, AR-25, AR-18): `POST /api/auth/signout`, then clear the query cache and go to `/`.
 * A signed-out 401 (`not_authenticated`, `session_invalid`: the server already cleared the cookie)
 * ends the same way; it never runs the sign-in redirect (`authRedirect: false`).
 *
 * The order matters: the page leaves `(app)` first and the cache is cleared when this page
 * unmounts. Clearing it while the page is still mounted would make the mounted `/api/me` queries
 * refetch, answer 401 and send the player to `/signin?next=…` instead of `/`.
 */
export function useSignOut() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const leaving = useRef(false);

  useEffect(
    () => () => {
      if (leaving.current) queryClient.clear();
    },
    [queryClient],
  );

  const leave = () => {
    leaving.current = true;
    router.replace(AFTER_SIGN_OUT);
  };

  const mutation = useMutation({
    mutationFn: () => apiSend("post", "/api/auth/signout", { authRedirect: false }),
    onSuccess: leave,
    onError: (error) => {
      if (isSignedOutError(error)) leave();
    },
  });

  const signedOut = mutation.isSuccess || (mutation.isError && isSignedOutError(mutation.error));
  return {
    signOut: () => mutation.mutate(),
    /** In flight, or done and on the way to `/`. */
    busy: mutation.isPending || signedOut,
    /** A failure that left the player signed in (network, 5xx, …). */
    failed: mutation.isError && !signedOut,
  };
}
