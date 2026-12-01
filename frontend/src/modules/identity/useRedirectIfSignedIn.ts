"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { useMe } from "@/shared/api";

import { AFTER_AUTH } from "./next";

/**
 * On `/signin` and `/signup`: a signed-in visitor goes to `/swing/new` (UX-DR45). The check runs
 * with `authRedirect: false`, so a 401 just leaves the form in place. Pass `enabled = false` once
 * the page's own sign-in/sign-up is in flight or done, so it does not race that navigation.
 */
export function useRedirectIfSignedIn(enabled = true) {
  const router = useRouter();
  const me = useMe({ authRedirect: false });
  const signedIn = me.data !== undefined;
  useEffect(() => {
    if (enabled && signedIn) router.replace(AFTER_AUTH);
  }, [enabled, signedIn, router]);
}
