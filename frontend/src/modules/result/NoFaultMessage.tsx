"use client";

import { cn } from "@/lib/utils";
import type { AnalysisResult } from "@/shared/api";
import { CoachMessage } from "@/shared/conversation";
import { REDUCED_MOTION_QUERY, useMedia } from "@/shared/evidence";
import { Button } from "@/shared/ui";

import { focusComposer } from "./askCoach";
import { RESULT_COPY as COPY } from "./copy";
import { JUMP_HEADING } from "./JumpHeading";
import { checkedLine, jumpId } from "./select";

type NoFaultMessageProps = {
  result: AnalysisResult;
  time: string;
  /** The composer's id while chat is on: adds "Ask the coach about this" (Story 6.5). */
  askCoachTarget?: string;
};

/**
 * The no-fault answer (Story 4.9): one coach message with "No verified fault found", the one coach
 * line (which depends on whether there is an observation) and the "Checked:" line built from the
 * result's own fault labels, possible ones tagged. While chat is on, a secondary "Ask the coach
 * about this" after the "Checked:" line focuses the composer (Story 6.5).
 */
export function NoFaultMessage({ result, time, askCoachTarget }: NoFaultMessageProps) {
  const hasObservation = Boolean(result.observation?.text?.trim());
  const checked = checkedLine(result);
  const reduced = useMedia(REDUCED_MOTION_QUERY);
  return (
    <CoachMessage time={time}>
      <div data-slot="no-fault" className="flex min-w-0 flex-col gap-2">
        <h2
          id={jumpId("no-fault")}
          tabIndex={-1}
          data-slot="no-fault-title"
          className={cn("type-fault-name break-words text-ink", JUMP_HEADING)}
        >
          {COPY.noFault}
        </h2>
        <p data-slot="no-fault-line">
          {hasObservation ? COPY.noFaultLineWithObservation : COPY.noFaultLineNoObservation}
        </p>
        {checked !== null ? (
          <p data-slot="checked-line" className="type-meta break-words text-ink-2">
            {checked}
          </p>
        ) : null}
        {askCoachTarget !== undefined ? (
          <Button
            variant="secondary"
            data-slot="ask-coach-about"
            className="mt-2 self-start"
            onClick={() => focusComposer(askCoachTarget, reduced)}
          >
            {COPY.jump.askCoachAbout}
          </Button>
        ) : null}
      </div>
    </CoachMessage>
  );
}
