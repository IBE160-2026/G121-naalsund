import { cn } from "@/lib/utils";

import { CONFIDENCE_WORD } from "./copy";

type Level = keyof typeof CONFIDENCE_WORD;

const LIT: Record<Level, number> = { high: 3, medium: 2, low: 1 };

const COLOUR: Record<Level, string> = {
  high: "text-confidence-high",
  medium: "text-confidence-medium",
  low: "text-confidence-low",
};

/** Word + colour + three bars (3/2/1 lit), never colour alone (DESIGN.md Confidence band). */
export function ConfidenceBand({ level, className }: { level: Level; className?: string }) {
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
      {CONFIDENCE_WORD[level]}
    </p>
  );
}
