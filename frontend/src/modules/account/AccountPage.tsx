"use client";

import { isSignedOutError, useMe } from "@/shared/api";
import { PageHeader } from "@/shared/layout";
import { Button, InlineMessage, LoadFailed, Placeholder } from "@/shared/ui";

import { ACCOUNT_COPY as COPY } from "./copy";
import { useSignOut } from "./useSignOut";

/**
 * `/account` (UX-DR40, UX-DR45): the title, the player's email from `/api/me` and a secondary
 * "Sign out" (no clay primary here). Epic 5 adds "Your analyses". On a phone the button sits at the
 * end of the content column, in the bottom third of the screen.
 */
export function AccountPage() {
  const me = useMe();
  const { signOut, busy, failed } = useSignOut();

  let body;
  if (me.data !== undefined) {
    body = (
      <>
        <p data-slot="account-email" className="type-body break-all text-ink-2">
          {me.data.email}
        </p>
        <div className="mt-auto flex flex-col items-start gap-3 md:mt-2">
          <Button variant="secondary" disabled={busy} onClick={signOut} className="w-full md:w-auto">
            {COPY.signOut}
          </Button>
          {failed ? <InlineMessage>{COPY.signOutFailed}</InlineMessage> : null}
        </div>
      </>
    );
  } else if (me.isError && !isSignedOutError(me.error)) {
    body = <LoadFailed onRetry={() => void me.refetch()} />;
  } else {
    body = (
      <div aria-busy="true" className="flex flex-1 flex-col gap-6">
        <Placeholder className="h-[21px] w-full max-w-[240px]" />
        <Placeholder className="mt-auto h-13 w-full rounded-full md:mt-2 md:w-[124px]" />
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-col gap-6">
      <PageHeader title={COPY.title} />
      {body}
    </div>
  );
}
