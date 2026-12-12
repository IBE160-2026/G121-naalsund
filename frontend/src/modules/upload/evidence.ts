// The Evidence model for the swing pages (Story 3.7): pure functions from the analysis read model to
// the shared panel's view model. Pins come from `partial_evidence` (or the result's evidence); the
// placeholders are this slice's copy. For a finished result, frame entries carry their key frame
// (Story 4.4) and the frame slots follow the main finding's rule events. A finished result also
// gets its result section (Story 4.5): frames, legend, measurements with their ruler strings, the
// cited measurement, clip checks and the remaining frames. Every number is an engine `display`.
import type { AnalysisResult, AnalysisView, EvidenceItem, FaultItem, KeyFrame, OverlayItem } from "@/shared/api";
import {
  arrowLabel,
  type EvidenceEntry,
  type EvidenceFrame,
  type EvidenceMeasurement,
  type EvidenceModel,
  type EvidenceResult,
  type EvidenceTarget,
  framePinName,
  frameTime,
  keyFrameAlt,
  MEASUREMENT_COPY,
  measurementPinName,
  pinName,
  pinNumber,
} from "@/shared/evidence";

import { EVIDENCE_COPY as COPY } from "./copy";

type Slot = "address" | "impact" | "measurement";
const SLOTS: readonly Slot[] = ["address", "impact", "measurement"];

/** Which placeholder an item fills; null for an item with no placeholder (the top frame). */
function slotOf(item: EvidenceItem): Slot | null {
  if (item.kind === "measurement") return "measurement";
  if (item.event === "address" || item.event === "impact") return item.event;
  return null;
}

const layoutOf = (slot: Slot | null) => (slot === "measurement" ? "measurement" : "frame");

function placeholders(status?: string): EvidenceEntry[] {
  return SLOTS.map((slot) => ({ kind: "placeholder", key: slot, layout: layoutOf(slot), name: COPY[slot], status }));
}

/** `/swing/new`, before upload: the diagram, three placeholders (names only), no pins, no peek. */
export function newSwingEvidence(): EvidenceModel {
  return { subtitle: COPY.none, entries: placeholders(), diagram: true, peek: false };
}

/** `/swing/{id}` on a cold load (no data yet): the three dashed placeholders in place, never a spinner. */
export function loadingEvidence(): EvidenceModel {
  return { subtitle: COPY.none, entries: placeholders(), diagram: false, peek: false };
}

/** `/swing/{id}` when the analysis failed to load: the shared load-failure line with its retry. */
export function failedEvidence(onRetry: () => void): EvidenceModel {
  return { subtitle: COPY.none, entries: [], diagram: false, peek: false, failed: { onRetry } };
}

/** The status a waiting placeholder shows: which step is drawing or measuring right now. */
function statusOf(view: AnalysisView): string | undefined {
  // A finished analysis never draws or measures, whatever its step list still says.
  if (view.status !== "queued" && view.status !== "running") return undefined;
  const running = (id: string) => view.progress.steps.some((s) => s.id === id && s.state === "running");
  if (running("pose") || running("events")) return COPY.drawing;
  if (running("measurements")) return COPY.measuring;
  return undefined;
}

/** The evidence known so far: the result's list once it is set and longer, else `partial_evidence`. */
function itemsOf(view: AnalysisView): EvidenceItem[] {
  const partial = view.progress.partial_evidence ?? [];
  const result = view.result?.evidence;
  return result && result.length > partial.length ? result : partial;
}

type FrameEvent = NonNullable<EvidenceItem["event"]>;
/** Key frames in event order (address, top, impact). */
const EVENT_ORDER: readonly FrameEvent[] = ["address", "top", "impact"];
const byEvent = (a: EvidenceItem, b: EvidenceItem) =>
  EVENT_ORDER.indexOf(a.event as FrameEvent) - EVENT_ORDER.indexOf(b.event as FrameEvent);

/** The main finding's fault when it is verified (it has a chain); else null (no fault, observation only). */
function mainFault(result: AnalysisResult): FaultItem | null {
  const fault = (result.faults ?? []).find((f) => f.key === result.main_finding);
  return fault && fault.outcome === "verified" ? fault : null;
}

/** The label of the measurement an arrow shows: the one whose `display` is the arrow's label. */
function arrowMeasurementLabel(result: AnalysisResult, frame: KeyFrame, fault: FaultItem | null): string | undefined {
  const label = arrowLabel(frame.overlay);
  if (!label) return undefined;
  const measurements = result.measurements ?? [];
  const deciding = measurements.find((m) => m.key === fault?.deciding_measurement && m.display === label);
  return (deciding ?? measurements.find((m) => m.display === label))?.label;
}

/** The key frame a frame entry draws: the result's frame for its event, served by the API. */
function frameOf(view: AnalysisView, item: EvidenceItem, fault: FaultItem | null): EvidenceFrame | undefined {
  const result = view.result;
  if (view.status !== "result" || !result || item.kind !== "key_frame" || !item.event) return undefined;
  const frame = (result.key_frames ?? []).find((k) => k.event === item.event);
  if (!frame) return undefined;
  const time = frameTime(item.t_ms);
  const name = item.label;
  return {
    src: `/api/analyses/${encodeURIComponent(view.id)}/keyframes/${encodeURIComponent(item.event)}`,
    width: frame.width,
    height: frame.height,
    overlay: frame.overlay,
    name,
    time,
    alt: keyFrameAlt({ name, time, overlay: frame.overlay, measurementLabel: arrowMeasurementLabel(result, frame, fault) }),
  };
}

/** Dashed overlay roles with a legend line, in legend order. */
const LEGEND_ROLES = ["address_line", "ghost", "downswing_path"] as const;

/** One legend line per dashed role drawn in the lead frames; none → no legend. */
function legendOf(entries: readonly EvidenceEntry[]): string[] {
  const overlay: OverlayItem[] = entries.flatMap((e) => (e.kind === "pin" && e.frame ? [...e.frame.overlay] : []));
  const dashed = new Set(overlay.filter((item) => item.style === "dashed").map((item) => item.role));
  return LEGEND_ROLES.filter((role) => dashed.has(role)).map((role) => MEASUREMENT_COPY.legend[role]);
}

/** The measurements in evidence order, each joined to its result item (display, band, ruler). */
function measurementsOf(result: AnalysisResult, items: EvidenceItem[]): EvidenceMeasurement[] {
  const byKey = new Map((result.measurements ?? []).map((m) => [m.key, m]));
  const possible = new Set(
    (result.faults ?? []).filter((f) => f.outcome === "possible").map((f) => f.deciding_measurement),
  );
  return items.flatMap((item) => {
    const n = pinNumber(item.id);
    const m = item.kind === "measurement" && item.measurement_key ? byKey.get(item.measurement_key) : undefined;
    if (n === null || !m) return [];
    return [
      {
        key: item.id,
        n,
        label: m.label,
        display: m.display,
        ruleDisplay: m.thresholds.fault.display,
        band: m.band,
        value: m.value,
        ...(m.ruler ? { ruler: m.ruler } : {}),
        possible: possible.has(m.key),
      },
    ];
  });
}

/**
 * The default cited measurement: the main verified fault's deciding measurement; with no verified
 * main fault the observation's measurement; else the first measurement in evidence order.
 */
function citedOf(result: AnalysisResult, fault: FaultItem | null, items: EvidenceItem[], measurements: EvidenceMeasurement[]): string | null {
  const keyOf = (measurementKey: string | undefined) =>
    measurementKey === undefined
      ? undefined
      : items.find((i) => i.kind === "measurement" && i.measurement_key === measurementKey && measurements.some((m) => m.key === i.id))?.id;
  const wanted = fault ? fault.deciding_measurement : result.observation?.measurement_key;
  return keyOf(wanted) ?? measurements[0]?.key ?? null;
}

/**
 * What each pin or citation leads to (Story 4.6), for every item with a valid `E<n>`: a measurement
 * named with its label, display and band (from the joined `measurements[]` item), a key frame with
 * its label and event time; an item that cannot be joined keeps the plain pin name.
 */
function targetsOf(result: AnalysisResult, items: EvidenceItem[]): Record<string, EvidenceTarget> {
  const byKey = new Map((result.measurements ?? []).map((m) => [m.key, m]));
  const targets: Record<string, EvidenceTarget> = {};
  for (const item of items) {
    const n = pinNumber(item.id);
    if (n === null) continue;
    const m = item.kind === "measurement" && item.measurement_key ? byKey.get(item.measurement_key) : undefined;
    const time = item.kind === "key_frame" ? frameTime(item.t_ms) : undefined;
    const name = m
      ? measurementPinName(n, m.label, m.display, m.band)
      : time
        ? framePinName(n, item.label, time)
        : pinName(n, item.label);
    targets[item.id] = { n, name };
  }
  return targets;
}

/** The clip checks: all of them, `warn` counted as passed, with the fps warning line. */
function clipChecksOf(result: AnalysisResult): EvidenceResult["clipChecks"] {
  const items = (result.clip_checks ?? []).map((c) => ({ key: c.key, outcome: c.outcome, display: c.display }));
  return {
    items,
    passed: items.filter((c) => c.outcome !== "fail").length,
    total: items.length,
    warning: result.fps_warning ?? null,
  };
}

/**
 * A finished result: the frame slots hold the key frames of the main finding's rule events (the
 * `key_frame` items its chain cites, in event order), then the measurements, then the other key
 * frames. With no verified main fault the slots stay address + impact. Each frame draws its key frame.
 * `entries` keeps that flat order; `result` is what the panel, drawer and tray show (Story 4.5).
 */
function resultEvidence(view: AnalysisView, items: EvidenceItem[]): EvidenceModel {
  const result = view.result as AnalysisResult;
  const fault = mainFault(result);
  const cited = new Set(fault?.chain.flatMap((link) => link.evidence_ids) ?? []);
  const frames = items.filter((i) => i.kind === "key_frame" && pinNumber(i.id) !== null).sort(byEvent);
  const leadFrames = frames.filter((i) => cited.has(i.id));
  const lead = leadFrames.length > 0 ? leadFrames : frames.filter((i) => i.event === "address" || i.event === "impact");
  const rest = frames.filter((i) => !lead.includes(i));
  const measurements = items.filter((i) => i.kind === "measurement");

  const pin = (item: EvidenceItem): EvidenceEntry[] => {
    const n = pinNumber(item.id);
    if (n === null) return [];
    const layout = item.kind === "measurement" ? "measurement" : "frame";
    const frame = frameOf(view, item, fault);
    return [{ kind: "pin", key: item.id, layout, n, label: item.label, ...(frame ? { frame } : {}) }];
  };
  const placeholder = (slot: Slot): EvidenceEntry => ({ kind: "placeholder", key: slot, layout: layoutOf(slot), name: COPY[slot] });

  const leadEntries: EvidenceEntry[] = [];
  if (leadFrames.length > 0) leadEntries.push(...lead.flatMap(pin));
  else
    for (const slot of ["address", "impact"] as const) {
      const found = lead.filter((i) => i.event === slot);
      leadEntries.push(...(found.length > 0 ? found.flatMap(pin) : [placeholder(slot)]));
    }
  const measured = measurements.flatMap(pin);
  const otherFrames = rest.flatMap(pin);
  const entries: EvidenceEntry[] = [
    ...leadEntries,
    ...(measured.length > 0 ? measured : [placeholder("measurement")]),
    ...otherFrames,
  ];
  const n = entries.filter((e) => e.kind === "pin").length;
  const cards = measurementsOf(result, items);
  const section: EvidenceResult = {
    frames: leadEntries,
    legend: legendOf(leadEntries),
    measurements: cards,
    cited: citedOf(result, fault, items, cards),
    clipChecks: clipChecksOf(result),
    otherFrames,
  };
  return {
    subtitle: n === 0 ? COPY.none : COPY.result,
    entries,
    diagram: false,
    peek: false,
    count: items.filter((i) => pinNumber(i.id) !== null).length,
    targets: targetsOf(result, items),
    // With no evidence at all the three placeholders stay (nothing to cite).
    ...(n > 0 ? { result: section } : {}),
  };
}

/**
 * `/swing/{id}`: pins replace their placeholders in place, in `partial_evidence` order; the first
 * measurement replaces the "Measurement" slot and the rest follow it; items with no placeholder (the
 * top frame) come at the end as frame entries. An ID that is not `E<n>` is skipped, never numbered.
 * A finished result orders its frames by the main finding and draws them (`resultEvidence`).
 */
export function analysisEvidence(view: AnalysisView): EvidenceModel {
  if (view.status === "result" && view.result) return resultEvidence(view, itemsOf(view));
  const active = view.status === "queued" || view.status === "running";
  const bySlot: Record<Slot, EvidenceEntry[]> = { address: [], impact: [], measurement: [] };
  const extra: EvidenceEntry[] = [];
  for (const item of itemsOf(view)) {
    const n = pinNumber(item.id);
    if (n === null) continue;
    const slot = slotOf(item);
    const entry: EvidenceEntry = { kind: "pin", key: item.id, layout: layoutOf(slot), n, label: item.label };
    (slot ? bySlot[slot] : extra).push(entry);
  }
  const status = statusOf(view);
  const entries: EvidenceEntry[] = SLOTS.flatMap((slot) =>
    bySlot[slot].length > 0
      ? bySlot[slot]
      : [{ kind: "placeholder", key: slot, layout: layoutOf(slot), name: COPY[slot], status } satisfies EvidenceEntry],
  );
  entries.push(...extra);
  const n = entries.filter((e) => e.kind === "pin").length;
  const subtitle = n === 0 ? COPY.none : active ? COPY.soFar(n) : COPY.total(n);
  return { subtitle, entries, diagram: false, peek: active };
}
