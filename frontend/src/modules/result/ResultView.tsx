"use client";

import { Fragment } from "react";

import type { AnalysisResult } from "@/shared/api";

import { AlsoChecked } from "./AlsoChecked";
import { WhySection } from "./ChainCard";
import { PractiseSection } from "./ExerciseCard";
import { ExplanationRow } from "./ExplanationRow";
import { NoFaultMessage } from "./NoFaultMessage";
import { ObservationCard } from "./ObservationCard";
import { ResultComposer } from "./ResultComposer";
import { verifiedFaults } from "./select";
import { VerdictSection } from "./VerdictSection";

/**
 * A finished result in the thread. With a verified fault: one verdict section per verified fault,
 * ordered by band (high → low) (Story 4.7); the collapsed full explanation; per verified fault its
 * Why and Practise sections (Story 4.8); then "Also checked" and the unverified observation (Story
 * 4.9). With none: the no-fault coach message with its "Checked:" line, the observation, then the
 * explanation. Both end with the disabled composer when chat is enabled (Story 4.10). Possible and
 * absent faults appear only in "Also checked" / "Checked:". Everything
 * shown comes from the result.
 */
export function ResultView({ result, time }: { result: AnalysisResult; time: string }) {
  const faults = verifiedFaults(result);
  if (faults.length === 0) {
    return (
      <div data-slot="result-view" className="flex min-w-0 flex-col gap-6">
        <NoFaultMessage result={result} time={time} />
        <ObservationCard observation={result.observation} />
        <ExplanationRow explanation={result.explanation} />
        <ResultComposer />
      </div>
    );
  }
  return (
    <div data-slot="result-view" className="flex min-w-0 flex-col gap-6">
      {faults.map((fault) => (
        <VerdictSection key={fault.key} result={result} fault={fault} time={time} />
      ))}
      <ExplanationRow explanation={result.explanation} />
      {faults.map((fault) => (
        <Fragment key={fault.key}>
          <WhySection result={result} fault={fault} time={time} />
          <PractiseSection fault={fault} several={faults.length > 1} time={time} />
        </Fragment>
      ))}
      <AlsoChecked result={result} />
      <ObservationCard observation={result.observation} />
      <ResultComposer />
    </div>
  );
}
