// Pure selection for the result view (Story 4.7): ordering, the verdict card's value parts, the feel
// cue's impact frame and the low band's film-better line. Nothing is formatted, computed or
// renumbered here: every string is the engine's, and pin numbers come from the `E<n>` IDs.
import type { AnalysisResult, EvidenceItem, FaultItem, FilmBetter } from "@/shared/api";
import { type ConfidenceLevel, pinNumber } from "@/shared/evidence";

import { RESULT_COPY as COPY } from "./copy";

const BAND_RANK: Record<ConfidenceLevel, number> = { high: 0, medium: 1, low: 2 };
const rank = (band: FaultItem["band"]) => (band === null ? 3 : BAND_RANK[band]);

/** The verified faults, high → medium → low (null band last); ties keep the result's order. */
export function verifiedFaults(result: AnalysisResult): FaultItem[] {
  // Array.prototype.sort is stable (ES2019), so equal bands keep their engine order.
  return result.faults.filter((f) => f.outcome === "verified").sort((a, b) => rank(a.band) - rank(b.band));
}

/** "{lead}, {band phrase}." — the label stands in for the lead on a result stored before Story 4.7. */
export function leadLine(fault: FaultItem): string {
  const lead = fault.lead?.trim() ? fault.lead : fault.label;
  return fault.band === null ? `${lead}.` : `${lead}, ${COPY.bandPhrase[fault.band]}.`;
}

/** The right half of the verdict card: the deciding measurement as its evidence pin shows it. */
export type CardValue = {
  /** The evidence ID (`E<n>`) the pin and the value cite. */
  key: string;
  label: string;
  /** The short `ruler.value_display` ("7%"), or the full `display` on a result without ruler. */
  value: string;
  /** "of body height" (only with a ruler). */
  unitLine: string | null;
  /** The fault threshold's display: `ruler.fault.display` ("9%"), else `thresholds.fault.display`. */
  rule: string;
};

/** Null when the deciding measurement or its numbered measurement evidence item is missing. */
export function cardValueOf(result: AnalysisResult, fault: FaultItem): CardValue | null {
  const measurement = (result.measurements ?? []).find((m) => m.key === fault.deciding_measurement);
  const item = (result.evidence ?? []).find(
    (e) => e.kind === "measurement" && e.measurement_key === fault.deciding_measurement && pinNumber(e.id) !== null,
  );
  if (!measurement || !item) return null;
  const ruler = measurement.ruler ?? null;
  return {
    key: item.id,
    label: measurement.label,
    value: ruler ? ruler.value_display : measurement.display,
    unitLine: ruler ? ruler.unit_line : null,
    rule: ruler ? ruler.fault.display : measurement.thresholds.fault.display,
  };
}

const isImpactFrame = (e: EvidenceItem) => e.kind === "key_frame" && e.event === "impact" && pinNumber(e.id) !== null;

/**
 * The key frame the feel cue points at: the `impact` key-frame item among the fault's chain
 * `evidence_ids`, else any `impact` key-frame item; null when there is none.
 */
export function impactFrameOf(result: AnalysisResult, fault: FaultItem): EvidenceItem | null {
  const evidence = result.evidence ?? [];
  const cited = new Set(fault.chain.flatMap((link) => link.evidence_ids));
  return evidence.find((e) => isImpactFrame(e) && cited.has(e.id)) ?? evidence.find(isImpactFrame) ?? null;
}

/** "Impact frame" → "impact frame" (only the first letter is lowered). */
export function lowerFirst(text: string): string {
  return text.charAt(0).toLowerCase() + text.slice(1);
}

/** The one film-better line under a low band's lead (UX-DR11): the first hint, engine order. */
export function filmBetterOf(result: AnalysisResult, fault: FaultItem): FilmBetter | null {
  if (fault.band !== "low") return null;
  return result.film_better[0] ?? null;
}
