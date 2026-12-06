"use client";

import type { ComponentProps } from "react";

import { Button } from "./button";
import { InlineMessage } from "./inline-message";
import { Sheet } from "./sheet";

/** The delete-analysis sheet copy (UX-DR42; the action labels are Story 5.6's conservative choice, D1). */
export const DELETE_ANALYSIS_COPY = {
  title: "Delete this analysis?",
  description: "Its result and key frames are removed. The swing clip stays in your swing library.",
  confirm: "Delete analysis",
  cancel: "Cancel",
  failed: "Couldn't delete. Nothing was removed. Try again.",
} as const;

type DeleteAnalysisSheetProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  busy: boolean;
  failed: boolean;
  onConfirm: () => void;
  finalFocus?: ComponentProps<typeof Sheet>["finalFocus"];
};

/**
 * "Delete this analysis?" (Story 5.6, UX-DR42), shared by the account page and the swing library:
 * the shared bottom sheet with the consequences, a dark "Delete analysis" then a secondary "Cancel".
 * Focus starts on the title, never on the destructive action. While the request runs both actions
 * are disabled and the sheet cannot be dismissed; a failure keeps it open with one inline line
 * under the actions, and "Delete analysis" stays retryable. Presentational: each page wires
 * `useDeleteAnalysis`.
 */
export function DeleteAnalysisSheet({ open, onOpenChange, busy, failed, onConfirm, finalFocus }: DeleteAnalysisSheetProps) {
  return (
    <Sheet
      open={open}
      onOpenChange={onOpenChange}
      title={DELETE_ANALYSIS_COPY.title}
      description={<p>{DELETE_ANALYSIS_COPY.description}</p>}
      initialFocus="title"
      finalFocus={finalFocus}
      busy={busy}
      actions={
        <>
          <Button variant="dark" disabled={busy} onClick={onConfirm}>
            {DELETE_ANALYSIS_COPY.confirm}
          </Button>
          <Button variant="secondary" disabled={busy} onClick={() => onOpenChange(false)}>
            {DELETE_ANALYSIS_COPY.cancel}
          </Button>
          {failed ? <InlineMessage>{DELETE_ANALYSIS_COPY.failed}</InlineMessage> : null}
        </>
      }
    />
  );
}
