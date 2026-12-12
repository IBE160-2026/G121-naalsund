// Pure selection for the result view (Story 4.7): ordering, the verdict card's value parts, the feel
// cue's impact frame and the low band's film-better line. Nothing is formatted, computed or
// renumbered here: every string is the engine's, and pin numbers come from the `E<n>` IDs.
import type { AnalysisResult, ChainLink, EvidenceItem, Exercise, FaultItem, FilmBetter } from "@/shared/api";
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

// --------------------------------------------------------------------------- Story 4.8: chain and exercises

export type ChainRole = ChainLink["role"];

const ROLE_ORDER: readonly ChainRole[] = ["cause", "mechanism", "fault"];

/** The fault's chain links in cause → mechanism → fault order; links with an unknown/missing role are skipped. */
export function chainLinksOf(fault: FaultItem): ChainLink[] {
  const links = fault.chain ?? [];
  return ROLE_ORDER.flatMap((role) => links.filter((link) => link?.role === role));
}

/** What every chain link shows of the deciding measurement (the engine gives no per-link measurement). */
export type ChainValue = {
  /** `ruler.value_display`, else the full `display`; null when the measurement is missing. */
  value: string | null;
  /** The measurement's band, else the fault's; null when neither. */
  band: ConfidenceLevel | null;
};

export function chainValueOf(result: AnalysisResult, fault: FaultItem): ChainValue {
  const measurement = (result.measurements ?? []).find((m) => m.key === fault.deciding_measurement);
  const ruler = measurement?.ruler ?? null;
  return {
    value: measurement ? (ruler ? ruler.value_display : measurement.display) : null,
    band: measurement?.band ?? fault.band ?? null,
  };
}

/** The exercises the Practise section shows: a mobility exercise without its notice is never shown. */
export function exercisesOf(fault: FaultItem): { drill: Exercise | null; mobility: Exercise | null } {
  const mobility = fault.mobility ?? null;
  return {
    drill: fault.drill ?? null,
    mobility: mobility && mobility.notice?.trim() ? mobility : null,
  };
}

// --------------------------------------------------------------------------- Story 4.9: also checked, no fault

/** The faults the engine checked that are not verified (possible / absent), in result order. */
export function otherFaults(result: AnalysisResult): FaultItem[] {
  return result.faults.filter((f) => f.outcome !== "verified");
}

/** What one "Also checked" row shows besides the fault's name and chip. */
export type AlsoCheckedRow = {
  /** The deciding measurement's band, else the fault's; null when neither. */
  band: ConfidenceLevel | null;
  /** The numbered measurement evidence item's ID (`E<n>`) the pin cites; null when there is none. */
  pinKey: string | null;
  /** The ink-2 line under the row; null when there is nothing to say. */
  line: string | null;
};

export function alsoCheckedRowOf(result: AnalysisResult, fault: FaultItem): AlsoCheckedRow {
  const measurement = (result.measurements ?? []).find((m) => m.key === fault.deciding_measurement);
  const item = (result.evidence ?? []).find(
    (e) => e.kind === "measurement" && e.measurement_key === fault.deciding_measurement && pinNumber(e.id) !== null,
  );
  const possible = fault.outcome === "possible";
  let line: string | null = possible ? COPY.noDrillShort : null;
  if (measurement) {
    const { potential, fault: faultLine } = measurement.thresholds;
    // The fault side is up when the fault threshold is at or above the potential one: the value sits below it.
    const side = faultLine.value >= potential.value ? "below" : "above";
    const faultDisplay = measurement.ruler ? measurement.ruler.fault.display : faultLine.display;
    const text = COPY.faultLine(measurement.label, measurement.display, side, faultDisplay);
    line = possible ? `${text} ${COPY.noDrillShort}` : text;
  }
  return {
    band: measurement?.band ?? fault.band ?? null,
    pinKey: item ? item.id : null,
    line,
  };
}

/** "Checked: " + every checked fault's label (first letter lowered, possible ones tagged), result order; null when none. */
export function checkedLine(result: AnalysisResult): string | null {
  const faults = result.faults ?? [];
  if (faults.length === 0) return null;
  return COPY.checked(faults.map((f) => lowerFirst(f.label) + (f.outcome === "possible" ? COPY.possibleTag : "")));
}

// --------------------------------------------------------------------------- Story 4.10: jump chips

export type JumpKind = "verdict" | "why" | "practise" | "also-checked" | "no-fault";

/** The one id of a jump target's heading, shared by the chip and the section: `jump-why-{fault key}`. */
export function jumpId(kind: JumpKind, faultKey?: string): string {
  return faultKey === undefined ? `jump-${kind}` : `jump-${kind}-${faultKey}`;
}

export type JumpTarget = { id: string; label: string };

/** Which reading order the chips follow: the desktop thread or the phone result (Story 4.11). */
export type JumpLayout = "desktop" | "phone";

/**
 * The chips of the "Jump to" bar in reading order, with the same conditions as the sections render.
 * Desktop: every verified fault's Verdict (band order), then per fault Why (with chain links) and
 * Practise (with a drill or mobility exercise), then "Also checked" (with another fault). Phone
 * (Story 4.11): the Verdicts, every Practise, "Also checked", then every Why. No verified fault →
 * one "Verdict" chip on the no-fault answer, on every layout.
 */
export function jumpTargetsOf(result: AnalysisResult, layout: JumpLayout = "desktop"): JumpTarget[] {
  const faults = verifiedFaults(result);
  if (faults.length === 0) return [{ id: jumpId("no-fault"), label: COPY.jump.verdict }];
  const several = faults.length > 1;
  const label = (base: string, fault: FaultItem) => (several ? COPY.jumpWithFault(base, fault.label) : base);
  const verdict = (f: FaultItem): JumpTarget[] => [{ id: jumpId("verdict", f.key), label: label(COPY.jump.verdict, f) }];
  const why = (f: FaultItem): JumpTarget[] =>
    chainLinksOf(f).length > 0 ? [{ id: jumpId("why", f.key), label: label(COPY.jump.why, f) }] : [];
  const practise = (f: FaultItem): JumpTarget[] => {
    const { drill, mobility } = exercisesOf(f);
    return drill !== null || mobility !== null
      ? [{ id: jumpId("practise", f.key), label: label(COPY.jump.practise, f) }]
      : [];
  };
  const also: JumpTarget[] =
    otherFaults(result).length > 0 ? [{ id: jumpId("also-checked"), label: COPY.jump.alsoChecked }] : [];
  if (layout === "phone") {
    return [...faults.flatMap(verdict), ...faults.flatMap(practise), ...also, ...faults.flatMap(why)];
  }
  return [...faults.flatMap(verdict), ...faults.flatMap((f) => [...why(f), ...practise(f)]), ...also];
}

// --------------------------------------------------------------------------- Story 4.11: phone result

/** Drills and mobility exercises the Practise sections show, summed over every verified fault. */
export function practiseCountOf(result: AnalysisResult): { drills: number; mobility: number } {
  let drills = 0;
  let mobility = 0;
  for (const fault of verifiedFaults(result)) {
    const shown = exercisesOf(fault);
    if (shown.drill !== null) drills += 1;
    if (shown.mobility !== null) mobility += 1;
  }
  return { drills, mobility };
}

const FRAME_EVENT_ORDER: readonly string[] = ["address", "top", "impact"];
const eventRank = (e: EvidenceItem) => {
  const i = FRAME_EVENT_ORDER.indexOf(e.event ?? "");
  return i === -1 ? FRAME_EVENT_ORDER.length : i;
};

/**
 * The evidence IDs of the phone verdict card's key-frame thumbnails: the key frames the fault's
 * chain cites, in event order (address, top, impact), at most two; none cited → the address and
 * impact frames. Only key-frame items with a valid `E<n>` ID count.
 */
export function verdictFrameKeysOf(result: AnalysisResult, fault: FaultItem): string[] {
  // Array.prototype.sort is stable: frames of the same event keep their evidence order.
  const frames = (result.evidence ?? [])
    .filter((e) => e.kind === "key_frame" && pinNumber(e.id) !== null)
    .sort((a, b) => eventRank(a) - eventRank(b));
  const cited = new Set((fault.chain ?? []).flatMap((link) => link?.evidence_ids ?? []));
  const own = frames.filter((e) => cited.has(e.id));
  const chosen = own.length > 0 ? own : frames.filter((e) => e.event === "address" || e.event === "impact");
  return chosen.slice(0, 2).map((e) => e.id);
}
