"use client";

import { Fragment, type ReactElement, type ReactNode } from "react";

import type { AnalysisResult } from "@/shared/api";

import { AlsoChecked } from "./AlsoChecked";
import { WhySection } from "./ChainCard";
import { PractiseSection } from "./ExerciseCard";
import { ExplanationRow } from "./ExplanationRow";
import { NoFaultMessage } from "./NoFaultMessage";
import { ObservationCard } from "./ObservationCard";
import { PractiseNextRow } from "./PractiseNextRow";
import { verifiedFaults } from "./select";
import { usePhoneLayout } from "./usePhoneLayout";
import { VerdictSection } from "./VerdictSection";

type ResultViewProps = {
  result: AnalysisResult;
  time: string;
  /** The coach chat, rendered last (none while chat is off). */
  chat?: ReactNode;
  /** The composer's id: the no-fault message's "Ask the coach about this" focuses it. */
  askCoachTarget?: string;
};

/**
 * A finished result in the thread. With a verified fault: one verdict section per verified fault,
 * ordered by band (high → low) (Story 4.7); the collapsed full explanation; per verified fault its
 * Why and Practise sections (Story 4.8); then "Also checked" and the unverified observation (Story
 * 4.9). With none: the no-fault coach message with its "Checked:" line, the observation, then the
 * explanation. Both end with the `chat` slot (Story 6.5: the route layer puts the coach chat there;
 * this slice never imports it); `askCoachTarget` is the composer's id for the "Ask the coach about
 * this" button on the no-fault message, unset while chat is off. Possible and
 * absent faults appear only in "Also checked" / "Checked:". Everything
 * shown comes from the result.
 *
 * Below 768px a result with a verified fault reads in the phone order (Story 4.11): the verdicts,
 * the "Next: what to practise" row, the explanation, every Practise section, "Also checked", every
 * Why section, the observation. The DOM order is the visual order (never CSS `order`), so tab order
 * follows reading order.
 */
export function ResultView({ result, time, chat, askCoachTarget }: ResultViewProps) {
  const faults = verifiedFaults(result);
  const phone = usePhoneLayout();
  if (faults.length === 0) {
    return (
      <div data-slot="result-view" className="flex min-w-0 flex-col gap-6">
        <NoFaultMessage result={result} time={time} askCoachTarget={askCoachTarget} />
        <ObservationCard observation={result.observation} />
        <ExplanationRow explanation={result.explanation} />
        {chat}
      </div>
    );
  }
  const several = faults.length > 1;
  const verdicts = faults.map((f) => <VerdictSection key={`verdict-${f.key}`} result={result} fault={f} time={time} />);
  const why = (f: (typeof faults)[number]) => <WhySection key={`why-${f.key}`} result={result} fault={f} time={time} />;
  const practise = (f: (typeof faults)[number]) => (
    <PractiseSection key={`practise-${f.key}`} fault={f} several={several} time={time} />
  );
  const explanation = <ExplanationRow key="explanation" explanation={result.explanation} />;
  const also = <AlsoChecked key="also-checked" result={result} />;
  // One flat list of keyed children in both orders: crossing 768px only reorders them, so each
  // section keeps its state (an opened explanation stays open).
  const children: ReactElement[] = phone
    ? [
        ...verdicts,
        <PractiseNextRow key="next" result={result} />,
        explanation,
        ...faults.map(practise),
        also,
        ...faults.map(why),
      ]
    : [...verdicts, explanation, ...faults.flatMap((f) => [why(f), practise(f)]), also];
  children.push(<ObservationCard key="observation" observation={result.observation} />);
  if (chat) children.push(<Fragment key="chat">{chat}</Fragment>);
  return (
    <div data-slot="result-view" data-layout={phone ? "phone" : undefined} className="flex min-w-0 flex-col gap-6">
      {children}
    </div>
  );
}
