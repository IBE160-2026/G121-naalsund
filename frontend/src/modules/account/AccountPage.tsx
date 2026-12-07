"use client";

import { useId, useState } from "react";

import { isSignedOutError, useMe } from "@/shared/api";
import { PageHeader } from "@/shared/layout";
import { Button, InlineMessage, LoadFailed, Placeholder } from "@/shared/ui";

import { ACCOUNT_COPY as COPY } from "./copy";
import { DeleteAccountSheet } from "./DeleteAccountSheet";
import { useDeleteAccount } from "./useDeleteAccount";
import { useSignOut } from "./useSignOut";
import { YourAnalyses } from "./YourAnalyses";

/**
 * `/account` (UX-DR40, UX-DR45): the title, the player's email from `/api/me`, "Your analyses"
 * (Story 5.6), a secondary "Sign out", then a secondary "Delete account" that opens the delete
 * confirmation sheet (no clay primary here), refetching `/api/me` so its counts are current
 * (Story 5.7). On a phone the buttons sit at the end of the content column, in the bottom third of
 * the screen.
 */
export function AccountPage() {
  const me = useMe();
  const { signOut, busy, failed } = useSignOut();
  const deletion = useDeleteAccount();
  const [deleteOpen, setDeleteOpen] = useState(false);
  const deleteMetaId = useId();

  // The sheet tells exactly what will be removed: refetch the counts on open (an upload made in
  // another tab since the page loaded); the sheet shows the cached counts and updates in place.
  // Never disabled because an analysis is queued or running (account delete is always allowed).
  const openDelete = () => {
    deletion.reset();
    void me.refetch();
    setDeleteOpen(true);
  };
  const onDeleteOpenChange = (next: boolean) => {
    if (!next && deletion.busy) return;
    setDeleteOpen(next);
  };

  let body;
  if (me.data !== undefined) {
    body = (
      <>
        <p data-slot="account-email" className="type-body break-all text-ink-2">
          {me.data.email}
        </p>
        <YourAnalyses analysesCount={me.data.analyses_count} />
        <div className="mt-auto flex flex-col items-start gap-3 md:mt-2">
          <Button variant="secondary" disabled={busy} onClick={signOut} className="w-full md:w-auto">
            {COPY.signOut}
          </Button>
          {failed ? <InlineMessage>{COPY.signOutFailed}</InlineMessage> : null}
          <Button
            variant="secondary"
            disabled={busy}
            onClick={openDelete}
            aria-describedby={deleteMetaId}
            className="w-full md:w-auto"
          >
            {COPY.deleteAccount}
          </Button>
          <p id={deleteMetaId} className="type-meta text-ink-2">
            {COPY.deleteAccountMeta}
          </p>
        </div>
        <DeleteAccountSheet
          open={deleteOpen}
          onOpenChange={onDeleteOpenChange}
          analysesCount={me.data.analyses_count}
          clipsCount={me.data.clips_count}
          busy={deletion.busy}
          failed={deletion.failed}
          onConfirm={deletion.deleteAccount}
        />
      </>
    );
  } else if (me.isError && !isSignedOutError(me.error)) {
    body = <LoadFailed onRetry={() => void me.refetch()} />;
  } else {
    body = (
      <div aria-busy="true" className="flex flex-1 flex-col gap-6">
        <Placeholder className="h-[21px] w-full max-w-[240px]" />
        <Placeholder className="mt-auto h-13 w-full rounded-full md:mt-2 md:w-[124px]" />
        <Placeholder className="h-13 w-full rounded-full md:w-[124px]" />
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
