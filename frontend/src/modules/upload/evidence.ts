// The Evidence model for the swing pages (Story 3.7): pure functions from the analysis read model to
// the shared panel's view model. Pins come from `partial_evidence` (or the result's evidence); the
// placeholders are this slice's copy.
import type { AnalysisView, EvidenceItem } from "@/shared/api";
import { type EvidenceEntry, type EvidenceModel, pinNumber } from "@/shared/evidence";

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

/**
 * `/swing/{id}`: pins replace their placeholders in place, in `partial_evidence` order; the first
 * measurement replaces the "Measurement" slot and the rest follow it; items with no placeholder (the
 * top frame) come at the end as frame entries. An ID that is not `E<n>` is skipped, never numbered.
 */
export function analysisEvidence(view: AnalysisView): EvidenceModel {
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
