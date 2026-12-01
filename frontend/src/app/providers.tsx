"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { signinHref } from "@/modules/identity";
import { ApiError, setUnauthorizedHandler } from "@/shared/api";

/** One retry for network and 5xx failures; a 4xx ApiError is final. */
export function shouldRetry(failureCount: number, error: unknown): boolean {
  if (error instanceof ApiError && error.status < 500) return false;
  return failureCount < 1;
}

/** Pages where a 401 never sends the visitor to sign in (they are the sign-in pages). */
const AUTH_PAGES = new Set(["/signin", "/signup"]);

type Navigate = (href: string) => void;

/**
 * The query client plus the signed-out handler: clear the query cache, then replace the location
 * with `/signin?next=<this page>` (AR-28). One redirect per location, however many queries answer
 * 401 meanwhile; `pathChanged()` re-arms it.
 */
function createClientWithAuthRedirect(replace: Navigate) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: shouldRetry, refetchOnWindowFocus: false } },
  });
  let redirectingFrom: string | null = null;
  const onUnauthorized = () => {
    const here = window.location.pathname + window.location.search;
    if (AUTH_PAGES.has(window.location.pathname) || redirectingFrom === here) return;
    redirectingFrom = here;
    queryClient.clear();
    replace(signinHref(here));
  };
  const pathChanged = () => {
    redirectingFrom = null;
  };
  return { queryClient, onUnauthorized, pathChanged };
}

/**
 * The app's one QueryClientProvider (composition root: `src/app/`). The signed-out handler is
 * registered in an effect for the client actually kept (StrictMode may build two) and removed on
 * unmount; the fetch client reads it when a response arrives, so effect timing is early enough.
 */
export function Providers({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [auth] = useState(() => createClientWithAuthRedirect((href) => router.replace(href)));
  useEffect(() => {
    setUnauthorizedHandler(auth.onUnauthorized);
    return () => setUnauthorizedHandler(null);
  }, [auth]);
  useEffect(() => {
    auth.pathChanged();
  }, [auth, pathname]);
  return <QueryClientProvider client={auth.queryClient}>{children}</QueryClientProvider>;
}
