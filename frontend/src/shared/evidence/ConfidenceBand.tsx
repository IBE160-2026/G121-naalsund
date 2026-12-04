import { cn } from "@/lib/utils";

import { type ConfidenceLevel, EVIDENCE_PANEL_COPY } from "./copy";

const LIT: Record<ConfidenceLevel, number> = { high: 3, medium: 2, low: 1 };

const COLOUR: Record<ConfidenceLevel, string> = {
  high: "text-confidence-high",
  medium: "text-confidence-medium",
  low: "text-confidence-low",
};

/**
 * The confidence band (DESIGN.md Confidence band, UX-DR14): three 4×11px bars (3/2/1 lit) and the
 * word in the same colour, never colour alone and never a percentage. Screen readers read the word.
 */
export function ConfidenceBand({ level, className }: { level: ConfidenceLevel; className?: string }) {
  return (
    <p
      data-slot="confidence-band"
      data-level={level}
      className={cn("flex items-center gap-[7px] type-confidence-word", COLOUR[level], className)}
    >
      <span aria-hidden="true" className="flex items-end gap-[2px]">
        {[0, 1, 2].map((i) => (
          <span
            key={i}
            data-lit={i < LIT[level]}
            className={cn("h-[11px] w-[4px] rounded-bar bg-current", i >= LIT[level] && "opacity-25")}
          />
        ))}
      </span>
      {EVIDENCE_PANEL_COPY.confidence(level)}
    </p>
  );
}
