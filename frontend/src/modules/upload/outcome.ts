// Pure outcome rules for the swing thread (Story 3.8). All coaching copy (reason labels and
// details, fault labels, the fps warning) comes from the server; only fixed copy is in `copy.ts`.
import type { AnalysisResult, AnalysisView, FaultItem } from "@/shared/api";
import { EVIDENCE_PANEL_COPY } from "@/shared/evidence";

import { FAILED_COPY, OUTCOME_COPY as COPY } from "./copy";
import { seconds } from "./format";

export { countWord } from "./copy";

/** A terminal status with an outcome; a `failed` analysis has none (see `failureAnnouncement`). */
export type Outcome = "result" | "rejection";

export function outcomeOf(view: AnalysisView): Outcome | null {
  return view.status === "result" || view.status === "rejection" ? view.status : null;
}

/** Whole seconds from `started_at` to `finished_at`, or null when either is missing. */
export function analysedSeconds(view: AnalysisView): number | null {
  if (view.started_at === null || view.finished_at === null) return null;
  const ms = Date.parse(view.finished_at) - Date.parse(view.started_at);
  return Number.isFinite(ms) ? Math.max(0, Math.round(ms / 1000)) : null;
}

/** The collapsed upload exchange's summary; parts whose data is missing are left out. */
export function systemLineText(view: AnalysisView): string {
  return COPY.systemLine({
    fileName: view.clip?.original_filename ?? null,
    length: view.clip ? seconds(view.clip.duration_ms) : null,
    analysedSeconds: analysedSeconds(view),
  });
}

export type Verdict =
  | { kind: "fault"; label: string; band: FaultItem["band"] }
  | { kind: "no_fault" };

/**
 * The verdict summary: the fault named by `main_finding`, or "no verified fault". Null when the
 * main finding names no fault in `faults` (an engine invariant break: nothing is invented).
 */
export function verdictOf(result: AnalysisResult | null): Verdict | null {
  if (result === null) return null;
  if (result.main_finding === "no_fault") return { kind: "no_fault" };
  const fault = result.faults.find((f) => f.key === result.main_finding);
  return fault ? { kind: "fault", label: fault.label, band: fault.band } : null;
}

/** The polite announcement for a finished analysis, or null when there is nothing to say. */
export function completionAnnouncement(view: AnalysisView): string | null {
  if (view.status === "rejection") return COPY.announce.rejection(view.result?.reasons.length ?? 0);
  if (view.status !== "result") return null;
  const verdict = verdictOf(view.result);
  if (verdict === null) return null;
  if (verdict.kind === "no_fault") return COPY.announce.noFault;
  return COPY.announce.fault(verdict.label, verdict.band === null ? null : EVIDENCE_PANEL_COPY.confidence(verdict.band));
}

/** The polite announcement for a failed analysis (Story 3.9): the failure coach message itself. */
export function failureAnnouncement(view: AnalysisView): string | null {
  return view.status === "failed" ? FAILED_COPY.message : null;
}

/**
 * The result header's meta line (Story 4.7): "Analysed in 41 s · 120 fps · down the line". The fps
 * is the clip's (`result.clip.fps`, else the read model's), rounded as the fps coach line rounds it;
 * a part whose data is missing is left out ("down the line" is always there).
 */
export function resultMetaText(view: AnalysisView): string {
  const fps = view.result?.clip?.fps ?? view.fps;
  return COPY.resultMeta({ analysedSeconds: analysedSeconds(view), fps: fps === null ? null : Math.round(fps) });
}
