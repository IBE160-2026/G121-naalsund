"use client";

import { cn } from "@/lib/utils";

import { EvidencePin } from "./EvidencePin";
import { type EvidenceEntry, pinName } from "./model";

const BOX =
  "flex w-full rounded-frame border-[1.4px] border-dashed border-hairline bg-paper p-3 text-left";
const HEIGHT = { frame: "min-h-[136px]", measurement: "min-h-[72px]" } as const;

type EvidenceEntryBoxProps = {
  entry: EvidenceEntry;
  selected: boolean;
  onSelect: (key: string) => void;
  className?: string;
};

/**
 * One Evidence entry (UX-DR11, UX-DR12): a dashed paper box. A placeholder shows its name and, while
 * a step fills it, the status line; never a spinner or an animation. A pinned entry is a button with
 * the teal pin and its label; selecting it tints it and draws a 2px teal outline.
 */
export function EvidenceEntryBox({ entry, selected, onSelect, className }: EvidenceEntryBoxProps) {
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
  return (
    <button
      type="button"
      data-slot="evidence-entry"
      data-entry={entry.key}
      aria-label={pinName(entry.n, entry.label)}
      aria-current={selected ? "true" : undefined}
      onClick={() => onSelect(entry.key)}
      className={cn(
        BOX,
        HEIGHT[entry.layout],
        "cursor-pointer flex-col items-start gap-2",
        selected && "bg-evidence-tint outline-2 outline-offset-0 outline-evidence-teal",
        className,
      )}
    >
      <EvidencePin n={entry.n} />
      <span className="type-meta text-ink">{entry.label}</span>
    </button>
  );
}
