// The Evidence view model a page registers (Story 3.7). A view model, not an API type: the slice
// that owns the data builds it (pins from `EvidenceItem`s, placeholders from its own copy).
import type { MeasurementRuler, OverlayItem } from "@/shared/api";

import { type ConfidenceLevel, EVIDENCE_PANEL_COPY } from "./copy";

/** A key frame an entry draws (Story 4.4): the JPEG URL, its upright size, the overlay and the caption. */
export type EvidenceFrame = {
  src: string;
  width: number;
  height: number;
  overlay: readonly OverlayItem[];
  /** The frame name (the evidence item's label), e.g. "Impact frame". */
  name: string;
  /** The caption time, e.g. "2.07 s"; none → no time. */
  time?: string;
  alt: string;
};

/** Frame entries sit two per row; measurement entries take the full width. */
export type EvidenceLayout = "frame" | "measurement";

export type EvidenceEntry =
  | {
      kind: "placeholder";
      /** Stable key (the slot name). */
      key: string;
      layout: EvidenceLayout;
      name: string;
      /** "drawing lines…" / "measuring…" while the step that fills it runs. */
      status?: string;
    }
  | {
      kind: "pin";
      /** The evidence ID (`E<n>`). */
      key: string;
      layout: EvidenceLayout;
      /** The pin number, parsed from the ID (never from the position). */
      n: number;
      label: string;
      /** The key frame to draw (a finished result); without it, or if its image fails, the dashed box. */
      frame?: EvidenceFrame;
    };

/** One measurement of a finished result (Story 4.5), as the Evidence cards and rows show it. */
export type EvidenceMeasurement = {
  /** The evidence ID (`E<n>`): the key a pin or citation selects. */
  key: string;
  n: number;
  label: string;
  /** The full display ("7% of body height"), for an old result without ruler and the rows. */
  display: string;
  /** The rule threshold's full display ("9% of body height"), stated in text for screen readers. */
  ruleDisplay: string;
  /** The measurement's band, shown as is (never computed or raised here). */
  band: ConfidenceLevel;
  /** The measured value: only used to position the ruler marker and fill. */
  value: number;
  /** The engine's ruler strings; none on a result stored before Story 4.5. */
  ruler?: MeasurementRuler;
  /** The measurement's fault is `possible`: the ruler also ticks the potential threshold. */
  possible: boolean;
};

/** One clip check row: ✓ (pass), the medium `!` (warn) or × (fail), and its display. */
export type EvidenceClipCheck = { key: string; outcome: "pass" | "warn" | "fail"; display: string };

/** The Evidence panel's result section (Story 4.5), in panel order. */
export type EvidenceResult = {
  /** The lead key frames (Story 4.4 slots: pins or placeholders). */
  frames: readonly EvidenceEntry[];
  /** One dashed-line legend item per dashed role in the lead frames' overlays (none → no legend). */
  legend: readonly string[];
  /** Every measurement, in evidence order. */
  measurements: readonly EvidenceMeasurement[];
  /** The default cited measurement's key (when the selection is not a measurement); null if none. */
  cited: string | null;
  clipChecks: {
    items: readonly EvidenceClipCheck[];
    /** `warn` counts as passed. */
    passed: number;
    total: number;
    /** The fps warning line (30–119 fps), or null. */
    warning: string | null;
  };
  /** The remaining key frames, after the clip checks. */
  otherFrames: readonly EvidenceEntry[];
};

export type EvidenceModel = {
  /** The one ink-2 line under the title. */
  subtitle: string;
  entries: readonly EvidenceEntry[];
  /** Show "Where to put the phone" with the placement diagram (before upload). */
  diagram?: boolean;
  /** On a phone, peek the tray at the bottom (while the analysis runs). */
  peek?: boolean;
  /** The chip and header count: evidence items with a valid `E<n>` ID; none → `pinCount`. */
  count?: number;
  /** The page's data failed to load: the shared load-failure line with this retry. */
  failed?: { onRetry: () => void };
  /** A finished result: frames, legend, measurement card, disclosures (replaces `entries` in the views). */
  result?: EvidenceResult;
  /** What a pin or citation can lead to (Story 4.6), by evidence ID: every item with a valid `E<n>`. */
  targets?: Readonly<Record<string, EvidenceTarget>>;
};

/** A pin or citation target (Story 4.6): its number and full accessible name. */
export type EvidenceTarget = { n: number; name: string };

/** `E<n>` → n; anything else → null (an entry is skipped rather than given a guessed number). */
export function pinNumber(id: string): number | null {
  const match = /^E([1-9]\d*)$/.exec(id);
  return match ? Number(match[1]) : null;
}

const lowerFirst = (label: string) => (label ? label.charAt(0).toLowerCase() + label.slice(1) : label);

/** A pin's accessible name: "Evidence 3, hip movement toward the ball". */
export function pinName(n: number, label: string): string {
  return EVIDENCE_PANEL_COPY.pin(n, lowerFirst(label));
}

/** A measurement target's name: "Evidence 3, hip movement toward the ball, 7% of body height, confidence high". */
export function measurementPinName(n: number, label: string, display: string, band: ConfidenceLevel): string {
  return EVIDENCE_PANEL_COPY.measurementPin(n, lowerFirst(label), display, band);
}

/** A key frame target's name: "Evidence 1, address frame, 0.84 s". */
export function framePinName(n: number, label: string, time: string): string {
  return EVIDENCE_PANEL_COPY.framePin(n, lowerFirst(label), time);
}

/** The accessible name of a pin for `key`: its target's name, else `pinName`. */
export function targetName(model: EvidenceModel | null, key: string, n: number, label: string): string {
  return model?.targets?.[key]?.name ?? pinName(n, label);
}

/** The number of pinned entries (the chip and panel count). */
export function pinCount(model: EvidenceModel): number {
  return model.entries.filter((e) => e.kind === "pin").length;
}

/** The chip and header count: the model's evidence count, else its pinned entries. */
export function evidenceCount(model: EvidenceModel): number {
  return model.count ?? pinCount(model);
}

/** The measurement the card shows: the selected entry if it is a measurement, else the default. */
export function citedMeasurement(result: EvidenceResult, selected: string | null): EvidenceMeasurement | null {
  const bySelection = selected === null ? undefined : result.measurements.find((m) => m.key === selected);
  return bySelection ?? result.measurements.find((m) => m.key === result.cited) ?? result.measurements[0] ?? null;
}
