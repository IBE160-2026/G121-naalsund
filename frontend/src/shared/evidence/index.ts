// The Evidence area (Story 3.7; UX-DR10–UX-DR14): panel, drawer, tray, peek, chip, pin, entries and
// the confidence band. A page registers its model; `src/app/(app)/layout.tsx` places the panel and
// the chips. Imports no slice and no src/app (ESLint boundaries).
export { ConfidenceBand } from "./ConfidenceBand";
export { type ConfidenceLevel, EVIDENCE_PANEL_COPY } from "./copy";
export { EvidenceChip } from "./EvidenceChip";
export { EvidenceDrawer } from "./EvidenceDrawer";
export { EvidenceEntryBox } from "./EvidenceEntryBox";
export { EvidencePanel } from "./EvidencePanel";
export { EvidencePeek, EvidencePeekSpacer } from "./EvidencePeek";
export { EvidencePin } from "./EvidencePin";
export { EvidenceProvider, useEvidence, useRegisterEvidence } from "./EvidenceProvider";
export { EvidenceTray } from "./EvidenceTray";
export { type EvidenceEntry, type EvidenceLayout, type EvidenceModel, pinCount, pinName, pinNumber } from "./model";
export { MD_QUERY, WIDE_QUERY, useEvidenceViewport, useMedia } from "./useMedia";
