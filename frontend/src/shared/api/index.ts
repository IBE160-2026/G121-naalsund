// Public surface of the API layer. Generated types come from `schema.d.ts` (`npm run gen:api`).
export { ApiError, apiGet, apiSend, isSignedOutError, setUnauthorizedHandler } from "./client";
export type { ClientErrorCode, ErrorCode } from "./client";
export { guideStepNumber } from "./guide";
export { queryKeys } from "./queryKeys";
export { ANALYSES_POLL_MS, analysesPollInterval, useAnalyses } from "./useAnalyses";
export { useConfig } from "./useConfig";
export { useDeleteAnalysis } from "./useDeleteAnalysis";
export type { DeleteAnalysisVars } from "./useDeleteAnalysis";
export { useMe } from "./useMe";
export { UploadNetworkError, uploadClip } from "./upload";
export type { UploadOptions } from "./upload";
export type { components, paths } from "./schema";

import type { components } from "./schema";

export type AnalysisListOut = components["schemas"]["AnalysisListOut"];
export type AnalysisListRow = components["schemas"]["AnalysisListRow"];
export type AnalysisResult = components["schemas"]["AnalysisResult"];
export type AnalysisView = components["schemas"]["AnalysisView"];
export type BasedOnItem = components["schemas"]["BasedOnItem"];
export type ChatExchange = components["schemas"]["ChatExchangeOut"];
export type ChatHistory = components["schemas"]["ChatHistoryOut"];
export type ChatMessage = components["schemas"]["ChatMessageOut"];
export type ChainLink = components["schemas"]["ChainLink"];
export type ClipCheck = components["schemas"]["ClipCheck"];
export type ClipUploadOut = components["schemas"]["UploadOut"];
export type ConfigOut = components["schemas"]["ConfigOut"];
export type ConsentOut = components["schemas"]["ConsentOut"];
export type EvidenceItem = components["schemas"]["EvidenceItem"];
export type Exercise = components["schemas"]["Exercise"];
export type Explanation = components["schemas"]["Explanation"];
export type FaultItem = components["schemas"]["FaultItem"];
export type FilmBetter = components["schemas"]["FilmBetter"];
export type GuideStep = components["schemas"]["GuideStep"];
export type KeyFrame = components["schemas"]["KeyFrame"];
export type LibraryOut = components["schemas"]["LibraryOut"];
export type LibraryRow = components["schemas"]["LibraryRow"];
export type MeasurementItem = components["schemas"]["MeasurementItem"];
export type MeasurementRuler = components["schemas"]["MeasurementRuler"];
export type MeOut = components["schemas"]["MeOut"];
/** One drawn item of a key frame overlay (point, segment, arrow or polyline), coordinates normalised to [0, 1]. */
export type OverlayItem = KeyFrame["overlay"][number];
export type ReasonItem = components["schemas"]["ReasonItem"];
export type SigninIn = components["schemas"]["SigninIn"];
export type SignupIn = components["schemas"]["SignupIn"];
export type StepProgress = components["schemas"]["StepProgress"];
export type UploadLimits = components["schemas"]["UploadLimitsOut"];
