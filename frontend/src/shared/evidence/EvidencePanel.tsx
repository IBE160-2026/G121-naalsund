"use client";

import { useId } from "react";

import { EVIDENCE_PANEL_COPY as COPY } from "./copy";
import { EVIDENCE_TITLE, EvidenceContent } from "./EvidenceContent";
import { EvidenceDrawer } from "./EvidenceDrawer";
import { EvidencePeek } from "./EvidencePeek";
import { useEvidence } from "./EvidenceProvider";
import { EvidenceTray } from "./EvidenceTray";
import { KeyFrameSheet } from "./KeyFrameSheet";

/**
 * The Evidence area by viewport (UX-DR10, UX-DR13): the sticky 408px column (card, hairline left
 * edge) at 1344px and wider, the right drawer at 768–1343px, the bottom tray and its peek below
 * 768px. Renders nothing while no page has registered an Evidence model, so pages without evidence
 * keep the two-column shell. On the wide panel a pin or citation selects and scrolls to its item; a
 * key frame (any viewport) also opens the larger frame sheet, mounted once here.
 */
export function EvidencePanel() {
  const { model, viewport, selected, select, openFrame } = useEvidence();
  const titleId = useId();
  if (!model) return null;
  return (
    <>
      {viewport === "wide" ? (
        <aside
          data-slot="evidence"
          aria-labelledby={titleId}
          className="sticky top-0 hidden h-dvh w-evidence-width shrink-0 overflow-y-auto border-l border-hairline bg-card p-panel-padding min-[1344px]:block"
        >
          <EvidenceContent
            model={model}
            title={
              <h2 id={titleId} className={EVIDENCE_TITLE}>
                {COPY.title}
              </h2>
            }
            selected={selected}
            onSelect={select}
            onOpenFrame={openFrame}
            scrollSelected
          />
        </aside>
      ) : null}
      <EvidenceDrawer />
      <EvidenceTray />
      <KeyFrameSheet />
      {viewport === "phone" && model.peek ? <EvidencePeek /> : null}
    </>
  );
}
