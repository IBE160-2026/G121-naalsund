// The Evidence view model a page registers (Story 3.7). A view model, not an API type: the slice
// that owns the data builds it (pins from `EvidenceItem`s, placeholders from its own copy).
import { EVIDENCE_PANEL_COPY } from "./copy";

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
    };

export type EvidenceModel = {
  /** The one ink-2 line under the title. */
  subtitle: string;
  entries: readonly EvidenceEntry[];
  /** Show "Where to put the phone" with the placement diagram (before upload). */
  diagram?: boolean;
  /** On a phone, peek the tray at the bottom (while the analysis runs). */
  peek?: boolean;
};

/** `E<n>` → n; anything else → null (an entry is skipped rather than given a guessed number). */
export function pinNumber(id: string): number | null {
  const match = /^E([1-9]\d*)$/.exec(id);
  return match ? Number(match[1]) : null;
}

/** A pin's accessible name: "Evidence 3, hip movement toward the ball". */
export function pinName(n: number, label: string): string {
  const lowered = label ? label.charAt(0).toLowerCase() + label.slice(1) : label;
  return EVIDENCE_PANEL_COPY.pin(n, lowered);
}

/** The number of pinned entries (the chip and panel count). */
export function pinCount(model: EvidenceModel): number {
  return model.entries.filter((e) => e.kind === "pin").length;
}
