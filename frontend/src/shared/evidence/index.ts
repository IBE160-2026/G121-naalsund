// The Evidence area (Story 3.7; UX-DR10–UX-DR14): panel, drawer, tray, peek, chip, pin, entries,
// the confidence band, the key frame with its overlay and sheet (Story 4.4), and the result section:
// measurement card, threshold ruler, measurement value and disclosures (Story 4.5); the citation
// parser, cite state and cite components (Story 4.6). A page registers
// its model; `src/app/(app)/layout.tsx` places the panel and the chips. Imports no slice and no
// src/app (ESLint boundaries).
export { CITATION_PATTERN, type CitationSegment, citationIds, countWords, splitCitations } from "./citations";
export { CitedText, CitedValue, CitePin, InlineCitation, PHONE_HIT_AREA } from "./Cite";
export { ConfidenceBand } from "./ConfidenceBand";
export { type ConfidenceLevel, EVIDENCE_PANEL_COPY, KEY_FRAME_COPY, MEASUREMENT_COPY } from "./copy";
export { Disclosure } from "./Disclosure";
export { EvidenceChip } from "./EvidenceChip";
export { EvidenceDrawer } from "./EvidenceDrawer";
export { EvidenceEntryBox } from "./EvidenceEntryBox";
export { EvidencePanel } from "./EvidencePanel";
export { EvidencePeek, EvidencePeekSpacer } from "./EvidencePeek";
export { EvidencePin } from "./EvidencePin";
export { EvidenceProvider, useEvidence, useRegisterEvidence } from "./EvidenceProvider";
export { DashedLegend, EvidenceResultSection, trayMeasurements } from "./EvidenceResult";
export { EvidenceTray } from "./EvidenceTray";
export { KeyFrame, KeyFrameOverlay, type KeyFrameProps } from "./KeyFrame";
export { arrowLabel, BOX_HEIGHT, BOX_WIDTH, fitRect, frameTime, keyFrameAlt } from "./frameGeometry";
export { KeyFrameSheet } from "./KeyFrameSheet";
export { MeasurementCard } from "./MeasurementCard";
export { MeasurementValue, type MeasurementValueSize } from "./MeasurementValue";
export {
  citedMeasurement,
  type EvidenceClipCheck,
  type EvidenceEntry,
  type EvidenceFrame,
  type EvidenceLayout,
  type EvidenceMeasurement,
  type EvidenceModel,
  type EvidenceResult,
  type EvidenceTarget,
  evidenceCount,
  framePinName,
  measurementPinName,
  pinCount,
  pinName,
  pinNumber,
  targetName,
} from "./model";
export { rulerGeometry, rulerPos, type RulerGeometry } from "./ruler";
export { ThresholdRuler } from "./ThresholdRuler";
export {
  LIT_PULSE,
  MD_QUERY,
  REDUCED_MOTION_QUERY,
  WIDE_QUERY,
  useEvidenceViewport,
  useLitPulse,
  useMedia,
} from "./useMedia";
