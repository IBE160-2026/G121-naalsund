"use client";

import type { ComponentProps } from "react";

import { Button, InlineMessage, Sheet } from "@/shared/ui";

import { LIBRARY_COPY as COPY } from "./copy";

type DeleteClipSheetProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** The clip has an analysis: offer "keep analysis" and "and analysis"; else one "Delete clip". */
  hasAnalysis: boolean;
  busy: boolean;
  failed: boolean;
  /** Delete the clip; `keepAnalysis` is the `keep_analysis` query value. */
  onDelete: (keepAnalysis: boolean) => void;
  finalFocus?: ComponentProps<typeof Sheet>["finalFocus"];
};

/**
 * "Delete this clip?" (Story 5.5, UX-DR42): the shared bottom sheet with full-width stacked dark
 * actions, "Delete clip, keep analysis" then "Delete clip and analysis" (one "Delete clip" when the
 * analysis is already gone). Focus starts on the title, never on a destructive action. While the
 * request runs the actions are disabled and the sheet cannot be dismissed; a failure keeps it open
 * with one inline line under the actions, and the actions stay retryable.
 */
export function DeleteClipSheet({
  open,
  onOpenChange,
  hasAnalysis,
  busy,
  failed,
  onDelete,
  finalFocus,
}: DeleteClipSheetProps) {
  return (
    <Sheet
      open={open}
      onOpenChange={onOpenChange}
      title={COPY.deleteTitle}
      initialFocus="title"
      finalFocus={finalFocus}
      busy={busy}
      actions={
        <>
          {hasAnalysis ? (
            <>
              <Button variant="dark" disabled={busy} onClick={() => onDelete(true)}>
                {COPY.deleteKeepAnalysis}
              </Button>
              <Button variant="dark" disabled={busy} onClick={() => onDelete(false)}>
                {COPY.deleteWithAnalysis}
              </Button>
            </>
          ) : (
            <Button variant="dark" disabled={busy} onClick={() => onDelete(true)}>
              {COPY.deleteClip}
            </Button>
          )}
          {failed ? <InlineMessage>{COPY.deleteFailed}</InlineMessage> : null}
        </>
      }
    />
  );
}
