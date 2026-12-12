"use client";

import { Sheet } from "@/shared/ui";

import { useEvidence } from "./EvidenceProvider";
import { KeyFrame } from "./KeyFrame";

/**
 * The larger key frame (Story 4.4, UX-DR15): the shared bottom sheet titled with the frame name,
 * showing the same frame and overlay, at most 480px wide from 768px. The provider owns it, so it
 * replaces an open drawer or tray (sheets never stack). Esc, a scrim tap or a swipe down close it;
 * focus returns to the frame that opened it, or to the Evidence chip when that frame has gone.
 */
export function KeyFrameSheet() {
  const { model, overlay, frameKey, closeOverlay, frameReturnFocus } = useEvidence();
  const entry = model?.entries.find((e) => e.kind === "pin" && e.key === frameKey);
  const frame = entry?.kind === "pin" ? entry.frame : undefined;
  return (
    <Sheet
      open={overlay === "frame" && frame !== undefined}
      onOpenChange={(open) => {
        if (!open) closeOverlay("frame");
      }}
      title={frame?.name ?? ""}
      finalFocus={frameReturnFocus}
      className="md:max-w-[480px]"
    >
      {frame ? <KeyFrame {...frame} /> : null}
    </Sheet>
  );
}
