// Pure outcome rules for the swing thread (Story 3.8). All coaching copy (reason labels and
// details, fault labels, the fps warning) comes from the server; only fixed copy is in `copy.ts`.
import type { AnalysisResult, AnalysisView, FaultItem, MeasurementItem } from "@/shared/api";
import { EVIDENCE_PANEL_COPY, pinNumber } from "@/shared/evidence";

import { FAILED_COPY, OUTCOME_COPY as COPY } from "./copy";
import { seconds } from "./format";

export { countWord } from "./copy";

/** A terminal status with an outcome; a `failed` analysis has none (see `failureAnnouncement`). */
export type Outcome = "result" | "rejection";

export function outcomeOf(view: AnalysisView): Outcome | null {
  return view.status === "result" || view.status === "rejection" ? view.status : null;
}

/**
 * The 1-based guide step of a reason's slug: its position in `/api/config` `guide_steps` (AR-28).
 * Null while the config is not loaded or when the slug is not in it; no number is ever guessed.
 */
export function guideStepNumber(slug: string, guideSteps: readonly string[] | undefined): number | null {
  const index = guideSteps?.indexOf(slug) ?? -1;
  return index < 0 ? null : index + 1;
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

/** The verified main fault's deciding measurement and the evidence item that pins it (Story 4.6). */
export type CitedValue = {
  /** The evidence ID (`E<n>`) a pin or citation of it selects. */
  key: string;
  n: number;
  label: string;
  /** The full engine display ("7% of body height"). */
  display: string;
  /** The measurement's own band, shown as is. */
  band: MeasurementItem["band"];
};

/**
 * The cited value under the verdict (Story 4.6): only for a verified main fault whose deciding
 * measurement has an evidence item with a valid `E<n>` ID; else null (no fault, possible only, or
 * nothing to pin).
 */
export function citedValueOf(result: AnalysisResult | null): CitedValue | null {
  if (result === null || result.main_finding === "no_fault") return null;
  const fault = result.faults.find((f) => f.key === result.main_finding);
  if (!fault || fault.outcome !== "verified") return null;
  const measurement = (result.measurements ?? []).find((m) => m.key === fault.deciding_measurement);
  const item = (result.evidence ?? []).find(
    (e) => e.kind === "measurement" && e.measurement_key === fault.deciding_measurement && pinNumber(e.id) !== null,
  );
  const n = item ? pinNumber(item.id) : null;
  if (!measurement || !item || n === null) return null;
  return { key: item.id, n, label: measurement.label, display: measurement.display, band: measurement.band };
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
