// The Evidence model for the swing pages (Story 3.7): pure functions from the analysis read model to
// the shared panel's view model. Pins come from `partial_evidence` (or the result's evidence); the
// placeholders are this slice's copy. For a finished result, frame entries carry their key frame
// (Story 4.4) and the frame slots follow the main finding's rule events.
import type { AnalysisResult, AnalysisView, EvidenceItem, FaultItem, KeyFrame } from "@/shared/api";
import {
  arrowLabel,
  type EvidenceEntry,
  type EvidenceFrame,
  type EvidenceModel,
  frameTime,
  keyFrameAlt,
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

/**
 * A finished result: the frame slots hold the key frames of the main finding's rule events (the
 * `key_frame` items its chain cites, in event order), then the measurements, then the other key
 * frames. With no verified main fault the slots stay address + impact. Each frame draws its key frame.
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

  const entries: EvidenceEntry[] = [];
  if (leadFrames.length > 0) entries.push(...lead.flatMap(pin));
  else
    for (const slot of ["address", "impact"] as const) {
      const found = lead.filter((i) => i.event === slot);
      entries.push(...(found.length > 0 ? found.flatMap(pin) : [placeholder(slot)]));
    }
  const measured = measurements.flatMap(pin);
  entries.push(...(measured.length > 0 ? measured : [placeholder("measurement")]));
  entries.push(...rest.flatMap(pin));
  const n = entries.filter((e) => e.kind === "pin").length;
  return { subtitle: n === 0 ? COPY.none : COPY.total(n), entries, diagram: false, peek: false };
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
