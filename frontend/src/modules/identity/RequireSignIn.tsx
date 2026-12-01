"use client";

import type { ReactNode } from "react";

import { isSignedOutError, useMe } from "@/shared/api";
import { LoadFailed, Placeholder } from "@/shared/ui";

/** Placeholders shaped like a page (title line + content box) while `/api/me` loads. */
function PagePlaceholder() {
  return (
    <main aria-busy="true" className="flex flex-1 flex-col gap-6 bg-paper px-gutter-mobile py-7">
      <Placeholder className="h-[36px] w-full max-w-[240px]" />
      <Placeholder className="h-[240px] w-full max-w-[640px] rounded-lg" />
    </main>
  );
}

/**
 * The protected `(app)` group's guard (AR-28, UX-DR45). While `/api/me` loads, or a 401 redirect
 * to `/signin?next=…` is in flight (the fetch client's registered handler does it), it shows
 * dashed placeholders, never a spinner. Any other failure shows the load-failure line with
 * "Try again". Signed in: the page.
 */
export function RequireSignIn({ children }: { children: ReactNode }) {
  const me = useMe();
  if (me.data !== undefined) return <>{children}</>;
  if (me.isError && !isSignedOutError(me.error)) {
    return (
      <main className="flex flex-1 flex-col gap-6 bg-paper px-gutter-mobile py-7">
        <LoadFailed onRetry={() => void me.refetch()} />
      </main>
    );
  }
  return <PagePlaceholder />;
}
