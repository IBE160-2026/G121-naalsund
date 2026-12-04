import { CoachMessage } from "@/shared/conversation";
import { ConfidenceBand } from "@/shared/evidence";

import { OUTCOME_COPY as COPY } from "./copy";
import type { Verdict } from "./outcome";

/**
 * The plain verdict summary (UX-DR8, Epic 4 replaces it with the full result view): the main
 * finding's label with its confidence band, or "No verified fault found" with no fault named.
 */
export function VerdictSummary({ verdict, time }: { verdict: Verdict; time: string }) {
  return (
    <CoachMessage time={time} className="min-w-0">
      <div data-slot="verdict-summary" data-kind={verdict.kind} className="flex min-w-0 flex-col gap-2">
        {verdict.kind === "fault" ? (
          <>
            <p className="type-fault-name break-words text-ink">{verdict.label}</p>
            {verdict.band !== null ? <ConfidenceBand level={verdict.band} /> : null}
          </>
        ) : (
          <p className="type-fault-name break-words text-ink">{COPY.noFault}</p>
        )}
      </div>
    </CoachMessage>
  );
}
