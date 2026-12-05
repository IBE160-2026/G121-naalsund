"use client";

import { Fragment } from "react";

import type { AnalysisResult } from "@/shared/api";
import { CoachMessage } from "@/shared/conversation";

import { WhySection } from "./ChainCard";
import { RESULT_COPY as COPY } from "./copy";
import { PractiseSection } from "./ExerciseCard";
import { ExplanationRow } from "./ExplanationRow";
import { verifiedFaults } from "./select";
import { VerdictSection } from "./VerdictSection";

/**
 * A finished result in the thread (Story 4.7): one verdict section per verified fault, ordered by
 * band (high → low), or "No verified fault found"; then the collapsed full explanation; then, per
 * verified fault in the same order, its Why (fault chain) and Practise (exercise card) sections
 * (Story 4.8). Possible and absent faults never get a section. Everything shown comes from the result.
 */
export function ResultView({ result, time }: { result: AnalysisResult; time: string }) {
  const faults = verifiedFaults(result);
  return (
    <div data-slot="result-view" className="flex min-w-0 flex-col gap-6">
      {faults.map((fault) => (
        <VerdictSection key={fault.key} result={result} fault={fault} time={time} />
      ))}
      {faults.length === 0 ? (
        <CoachMessage time={time}>
          <p data-slot="no-fault" className="type-fault-name break-words text-ink">
            {COPY.noFault}
          </p>
        </CoachMessage>
      ) : null}
      <ExplanationRow explanation={result.explanation} />
      {faults.map((fault) => (
        <Fragment key={fault.key}>
          <WhySection result={result} fault={fault} time={time} />
          <PractiseSection fault={fault} several={faults.length > 1} time={time} />
        </Fragment>
      ))}
    </div>
  );
}
