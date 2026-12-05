import { CoachMessage } from "@/shared/conversation";
import { CitedText, CitedValue, ConfidenceBand, EvidencePin, MeasurementValue } from "@/shared/evidence";

import { OUTCOME_COPY as COPY } from "./copy";
import type { CitedValue as CitedValueData, Verdict } from "./outcome";

type VerdictSummaryProps = {
  verdict: Verdict;
  time: string;
  /** The verified main fault's deciding measurement (Story 4.6); null → no cited value row. */
  cited?: CitedValueData | null;
  /** The coach's explanation text with its `[E<n>]` citations; empty or none → not shown. */
  explanation?: string | null;
};

/**
 * The plain verdict summary (UX-DR8, Story 4.7 replaces it with the verdict card): the main
 * finding's label with its confidence band, or "No verified fault found" with no fault named. Until
 * then (Story 4.6) it also shows the cited value under the band, a button to its evidence, and the
 * explanation with its citations, so every pin and citation in the thread leads to its evidence.
 */
export function VerdictSummary({ verdict, time, cited = null, explanation = null }: VerdictSummaryProps) {
  const text = explanation?.trim() ? explanation : null;
  return (
    <CoachMessage time={time} className="min-w-0">
      <div data-slot="verdict-summary" data-kind={verdict.kind} className="flex min-w-0 flex-col gap-2">
        {verdict.kind === "fault" ? (
          <>
            <p className="type-fault-name break-words text-ink">{verdict.label}</p>
            {verdict.band !== null ? <ConfidenceBand level={verdict.band} /> : null}
            {cited !== null ? (
              <CitedValue evidenceKey={cited.key} className="mt-2 p-1">
                <span className="flex items-center gap-2">
                  <EvidencePin n={cited.n} />
                  <span className="type-label-strong text-ink">{cited.label}</span>
                </span>
                <MeasurementValue display={cited.display} band={cited.band} size="row" className="gap-1" />
              </CitedValue>
            ) : null}
          </>
        ) : (
          <p className="type-fault-name break-words text-ink">{COPY.noFault}</p>
        )}
        {text !== null ? (
          <p data-slot="verdict-explanation" className="mt-2 type-body break-words text-ink">
            <CitedText text={text} />
          </p>
        ) : null}
      </div>
    </CoachMessage>
  );
}
