import type { AnalysisResult, FaultItem } from "@/shared/api";
import { InlineCitation, pinNumber } from "@/shared/evidence";

import { RESULT_COPY as COPY } from "./copy";
import { impactFrameOf, lowerFirst } from "./select";

/**
 * The feel cue (DESIGN.md Feel cue, Story 4.7): a clay quote mark, the fault's own cue from the
 * result in italic Newsreader, and the meta line "Feel cue · check it in the impact frame [2]" citing
 * the fault's impact key frame (without one, just "Feel cue"). Nothing when the result has no cue.
 */
export function FeelCue({ result, fault }: { result: AnalysisResult; fault: FaultItem }) {
  const cue = fault.feel_cue?.trim() ? fault.feel_cue : null;
  if (cue === null) return null;
  const frame = impactFrameOf(result, fault);
  const n = frame ? pinNumber(frame.id) : null;
  return (
    <figure data-slot="feel-cue" className="flex min-w-0 gap-3">
      <span aria-hidden="true" className="type-quote-mark-mobile leading-none text-clay md:type-quote-mark">
        “
      </span>
      <div className="flex min-w-0 flex-col gap-2">
        <blockquote className="type-feel-cue-mobile break-words text-ink md:type-feel-cue">
          <p>{cue}</p>
        </blockquote>
        <figcaption data-slot="feel-cue-meta" className="type-meta text-ink-2">
          {frame !== null && n !== null ? (
            <>
              {COPY.feelCueCheck(lowerFirst(frame.label))}
              <InlineCitation evidenceKey={frame.id} raw={`[${n}]`} />
            </>
          ) : (
            COPY.feelCue
          )}
        </figcaption>
      </div>
    </figure>
  );
}
