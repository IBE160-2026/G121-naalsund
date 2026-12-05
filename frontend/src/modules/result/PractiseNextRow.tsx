"use client";

import type { AnalysisResult } from "@/shared/api";
import { REDUCED_MOTION_QUERY, useMedia } from "@/shared/evidence";

import { RESULT_COPY as COPY } from "./copy";
import { jumpTo } from "./JumpHeading";
import { exercisesOf, jumpId, practiseCountOf, verifiedFaults } from "./select";

/**
 * The phone result's "Next: what to practise" row (Story 4.11; mockup 03): a full-width card pill
 * under the verdicts' feel cue, with the drill and mobility count of every verified fault at the
 * right. Activating it scrolls to the first Practise section and focuses its heading, like a jump
 * chip. Nothing when no verified fault has an exercise to show.
 */
export function PractiseNextRow({ result }: { result: AnalysisResult }) {
  const reduced = useMedia(REDUCED_MOTION_QUERY);
  const { drills, mobility } = practiseCountOf(result);
  const first = verifiedFaults(result).find((f) => {
    const { drill, mobility: m } = exercisesOf(f);
    return drill !== null || m !== null;
  });
  if (first === undefined || drills + mobility === 0) return null;
  const target = jumpId("practise", first.key);
  return (
    <button
      type="button"
      data-slot="practise-next"
      data-target={target}
      onClick={() => jumpTo(target, reduced)}
      className="flex min-h-11 w-full cursor-pointer items-center justify-between gap-3 rounded-full border border-hairline bg-card px-5 py-2 text-left"
    >
      <span className="type-label-strong text-ink">{COPY.practiseNext}</span>{" "}
      <span data-slot="practise-next-count" className="shrink-0 type-meta text-ink-2">
        {COPY.practiseCount(drills, mobility)}
      </span>
    </button>
  );
}
