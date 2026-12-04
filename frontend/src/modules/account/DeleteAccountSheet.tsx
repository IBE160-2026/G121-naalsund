"use client";

import { Button, InlineMessage, Sheet } from "@/shared/ui";

import { ACCOUNT_COPY as COPY } from "./copy";

type DeleteAccountSheetProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  analysesCount: number;
  clipsCount: number;
  busy: boolean;
  failed: boolean;
  onConfirm: () => void;
};

/**
 * The delete confirmation (UX-DR41, UX-DR42, UX-DR43): the shared bottom sheet with the
 * consequences, a dark "Delete everything" and a secondary "Keep my account". Focus starts on the
 * title, never on the destructive action. While the request is in flight both actions are disabled
 * and the sheet cannot be dismissed; a failure shows one inline line under the actions.
 */
export function DeleteAccountSheet({
  open,
  onOpenChange,
  analysesCount,
  clipsCount,
  busy,
  failed,
  onConfirm,
}: DeleteAccountSheetProps) {
  return (
    <Sheet
      open={open}
      onOpenChange={onOpenChange}
      title={COPY.deleteTitle}
      description={<p>{COPY.deleteConsequences(analysesCount, clipsCount)}</p>}
      initialFocus="title"
      busy={busy}
      actions={
        <>
          <Button variant="dark" disabled={busy} onClick={onConfirm}>
            {COPY.deleteConfirm}
          </Button>
          <Button variant="secondary" disabled={busy} onClick={() => onOpenChange(false)}>
            {COPY.deleteKeep}
          </Button>
          {failed ? <InlineMessage>{COPY.deleteFailed}</InlineMessage> : null}
        </>
      }
    />
  );
}
