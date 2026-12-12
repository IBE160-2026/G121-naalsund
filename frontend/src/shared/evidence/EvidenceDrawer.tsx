"use client";

import { Dialog } from "@base-ui/react/dialog";
import { X } from "lucide-react";

import { EVIDENCE_PANEL_COPY as COPY } from "./copy";
import { EVIDENCE_TITLE, EvidenceContent } from "./EvidenceContent";
import { useEvidence } from "./EvidenceProvider";

/**
 * The Evidence drawer at 768–1343px (UX-DR13): 408px on card at the right, over the scrim, with
 * "Close evidence" at the top right. A modal dialog (Base UI): focus moves in and is trapped; Esc,
 * the close button or a scrim click close it, and focus returns to the chip, pin or citation that
 * opened it. A key frame opens its sheet in place of the drawer (sheets never stack).
 */
export function EvidenceDrawer() {
  const { model, overlay, selected, select, openOverlay, closeOverlay, openFrame, overlayReturnFocus } = useEvidence();
  if (!model) return null;
  return (
    <Dialog.Root open={overlay === "drawer"} onOpenChange={(open) => (open ? openOverlay() : closeOverlay("drawer"))}>
      <Dialog.Portal>
        <Dialog.Backdrop data-slot="evidence-scrim" className="fixed inset-0 bg-scrim" />
        <Dialog.Popup
          data-slot="evidence-drawer"
          aria-modal="true"
          // Replaced by the key frame sheet: that sheet takes focus, so returning it here would steal it.
          // Opened by a pin or citation: focus returns to it (Story 4.6).
          finalFocus={overlay === "frame" ? false : overlayReturnFocus}
          className="fixed top-0 right-0 flex h-dvh w-evidence-width max-w-full flex-col overflow-y-auto overscroll-contain border-l border-hairline bg-card p-panel-padding text-ink outline-none"
        >
          <Dialog.Close
            aria-label={COPY.close}
            className="absolute top-4 right-4 inline-flex size-11 cursor-pointer items-center justify-center rounded-full text-ink"
          >
            <X aria-hidden="true" className="size-5" />
          </Dialog.Close>
          <EvidenceContent
            model={model}
            title={<Dialog.Title className={EVIDENCE_TITLE}>{COPY.title}</Dialog.Title>}
            selected={selected}
            onSelect={select}
            onOpenFrame={openFrame}
            scrollSelected
            headerClassName="pr-12"
          />
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
