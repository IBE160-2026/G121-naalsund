"use client";

import type { ReactNode } from "react";

import { isSignedOutError, useMe } from "@/shared/api";
import { LoadFailed, Placeholder } from "@/shared/ui";

/** Placeholders shaped like a page (title line + content box) while `/api/me` loads. */
function PagePlaceholder() {
  return (
    <div data-slot="page-placeholder" aria-busy="true" className="flex flex-1 flex-col gap-6">
      <Placeholder className="h-[36px] w-full max-w-[240px]" />
      <Placeholder className="h-[240px] w-full max-w-[640px] rounded-lg" />
    </div>
  );
}

/**
 * The protected `(app)` group's guard (AR-28, UX-DR45). While `/api/me` loads, or a 401 redirect
 * to `/signin?next=…` is in flight (the fetch client's registered handler does it), it shows
 * dashed placeholders, never a spinner. Any other failure shows the load-failure line with
 * "Try again". Signed in: the page. It renders inside the app shell's `<main>`, so it uses plain
 * wrappers (one `<main>` per page).
 */
export function RequireSignIn({ children }: { children: ReactNode }) {
  const me = useMe();
  if (me.data !== undefined) return <>{children}</>;
  if (me.isError && !isSignedOutError(me.error)) {
    return (
      <div data-slot="page-load-failed" className="flex flex-1 flex-col gap-6">
        <LoadFailed onRetry={() => void me.refetch()} />
      </div>
    );
  }
  return <PagePlaceholder />;
}
