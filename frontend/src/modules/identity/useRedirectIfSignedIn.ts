"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { useMe } from "@/shared/api";

import { AFTER_AUTH } from "./next";

/**
 * On `/`, `/signin` and `/signup`: a signed-in visitor goes to `/swing/new` (UX-DR45). The check runs
 * with `authRedirect: false`, so a 401 just leaves the form in place. Pass `enabled = false` once
 * the page's own sign-in/sign-up is in flight or done, so it does not race that navigation.
 */
export function useRedirectIfSignedIn(enabled = true) {
  const router = useRouter();
  const me = useMe({ authRedirect: false });
  // Only an answer fetched after this page mounted counts. A copy left in the cache by the page
  // the visitor just left (sign out, account deleted: that page clears the cache only when it
  // unmounts, after this page's first render) would otherwise send a signed-out visitor to
  // `/swing/new` and on to `/signin`. A 401 refetch leaves the stale data in place, so `isSuccess`
  // is checked too.
  const signedIn = me.isSuccess && me.isFetchedAfterMount;
  useEffect(() => {
    if (enabled && signedIn) router.replace(AFTER_AUTH);
  }, [enabled, signedIn, router]);
}
