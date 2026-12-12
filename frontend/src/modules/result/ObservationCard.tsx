import type { AnalysisResult } from "@/shared/api";
import { ConfidenceBand } from "@/shared/evidence";

import { RESULT_COPY as COPY } from "./copy";

const DASH_STROKE = 1.2;
/** `rounded-md` (14px, `shared/ui/placeholder.tsx` RADIUS_PX.md). */
const CARD_RADIUS = 14;

/**
 * The unverified observation (Story 4.9; DESIGN.md Observation card): paper fill with a 1.2px ink-2
 * dashed (5 4) outline drawn as an SVG rect (a CSS dashed border cannot set the pattern), the exact
 * label, the result's own text in italic Newsreader, a band that is always low and the no-drill
 * line. Never a drill or mobility name. No observation or blank text → nothing.
 */
export function ObservationCard({ observation }: { observation: AnalysisResult["observation"] }) {
  const text = observation?.text?.trim() ? observation.text : null;
  if (text === null) return null;
  const rx = CARD_RADIUS - DASH_STROKE / 2;
  return (
    <div data-slot="observation-card" className="relative flex min-w-0 flex-col gap-3 rounded-md bg-paper p-5">
      <svg
        data-slot="observation-outline"
        aria-hidden="true"
        focusable="false"
        className="pointer-events-none absolute top-[0.6px] left-[0.6px] size-[calc(100%-1.2px)] overflow-visible"
      >
        <rect
          width="100%"
          height="100%"
          rx={rx}
          ry={rx}
          strokeWidth={DASH_STROKE}
          strokeDasharray="5 4"
          className="fill-none stroke-ink-2"
        />
      </svg>
      <p data-slot="observation-label" className="relative type-label-sm text-ink-2">
        {COPY.unverifiedLabel}
      </p>
      <p data-slot="observation-text" className="relative type-feel-cue-mobile break-words text-ink md:type-feel-cue">
        {text}
      </p>
      <ConfidenceBand level="low" className="relative" />
      <p data-slot="observation-no-drill" className="relative type-meta text-ink-2">
        {COPY.noDrill}
      </p>
    </div>
  );
}
