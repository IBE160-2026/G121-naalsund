"use client";

import { useId, useState } from "react";

import { cn } from "@/lib/utils";

import { EvidencePin } from "./EvidencePin";
import { KeyFrame } from "./KeyFrame";
import { useEvidence } from "./EvidenceProvider";
import { type EvidenceEntry, targetName } from "./model";
import { useLitPulse } from "./useMedia";

const BOX =
  "flex w-full rounded-frame border-[1.4px] border-dashed border-hairline bg-paper p-3 text-left";
const HEIGHT = { frame: "min-h-[136px]", measurement: "min-h-[72px]" } as const;
/** A cited key frame: the teal outline 3px outside the frame (DESIGN.md Key frame). */
export const CITED_FRAME = "outline-[3px] outline-offset-[3px] outline-evidence-teal";
/** A selected or lit entry box: the evidence tint and a 2px teal outline. */
export const LIT_BOX = "bg-evidence-tint outline-2 outline-offset-0 outline-evidence-teal";

type EvidenceEntryBoxProps = {
  entry: EvidenceEntry;
  selected: boolean;
  onSelect: (key: string) => void;
  /** Activating an entry that draws a key frame opens the larger frame sheet (Story 4.4). */
  onOpenFrame?: (key: string, opener: HTMLElement) => void;
  className?: string;
};

/**
 * One Evidence entry (UX-DR11, UX-DR12): a dashed paper box. A placeholder shows its name and, while
 * a step fills it, the status line; never a spinner or an animation. A pinned entry is a button with
 * the teal pin and its label; selecting it tints it and draws a 2px teal outline. A pinned entry
 * with a key frame draws the frame (pin in the corner, caption under it); selected, the frame gets
 * the 3px teal outline outside it. If the frame's image fails, it falls back to the dashed box.
 * An entry the latest coach answer cites (`litPins`, Story 6.6) is lit the same way, carries
 * `data-lit` and plays one short pulse (none under reduced motion).
 */
export function EvidenceEntryBox({ entry, selected, onSelect, onOpenFrame, className }: EvidenceEntryBoxProps) {
  const imgId = useId();
  const { model, litPins } = useEvidence();
  const pulse = useLitPulse();
  // The source whose image failed: the dashed fallback lasts until the entry remounts (never a retry loop).
  const [failedSrc, setFailedSrc] = useState<string | null>(null);
  if (entry.kind === "placeholder") {
    return (
      <div
        data-slot="evidence-placeholder"
        data-entry={entry.key}
        className={cn(BOX, HEIGHT[entry.layout], "flex-col items-center justify-center gap-1 text-center", className)}
      >
        <p className="type-meta text-ink-2">{entry.name}</p>
        {entry.status ? (
          <p data-slot="evidence-status" className="type-meta text-ink-2">
            {entry.status}
          </p>
        ) : null}
      </div>
    );
  }
  const lit = litPins.includes(entry.key);
  const frame = entry.frame && entry.frame.src !== failedSrc ? entry.frame : undefined;
  // The full name from the model's targets (Story 4.6): value and band, or the frame time.
  const name = targetName(model, entry.key, entry.n, entry.label);
  if (frame) {
    return (
      <button
        type="button"
        data-slot="evidence-entry"
        data-entry={entry.key}
        data-frame=""
        data-lit={lit || undefined}
        aria-label={name}
        aria-describedby={imgId}
        aria-current={selected ? "true" : undefined}
        aria-haspopup={onOpenFrame ? "dialog" : undefined}
        onClick={(event) => (onOpenFrame ? onOpenFrame(entry.key, event.currentTarget) : onSelect(entry.key))}
        className={cn("flex w-full cursor-pointer rounded-frame text-left", className)}
      >
        <KeyFrame
          {...frame}
          imgId={imgId}
          onError={() => setFailedSrc(frame.src)}
          boxClassName={cn((selected || lit) && CITED_FRAME, lit && pulse) || undefined}
        >
          <EvidencePin n={entry.n} className="absolute top-2 left-2" />
        </KeyFrame>
      </button>
    );
  }
  return (
    <button
      type="button"
      data-slot="evidence-entry"
      data-entry={entry.key}
      data-lit={lit || undefined}
      aria-label={name}
      aria-current={selected ? "true" : undefined}
      onClick={() => onSelect(entry.key)}
      className={cn(
        BOX,
        HEIGHT[entry.layout],
        "cursor-pointer flex-col items-start gap-2",
        (selected || lit) && LIT_BOX,
        lit && pulse,
        className,
      )}
    >
      <EvidencePin n={entry.n} />
      <span className="type-meta text-ink">{entry.label}</span>
    </button>
  );
}
