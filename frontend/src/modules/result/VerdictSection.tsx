"use client";

import Link from "next/link";

import { cn } from "@/lib/utils";
import { type AnalysisResult, type FaultItem, guideStepNumber, useConfig } from "@/shared/api";
import { CoachMessage } from "@/shared/conversation";

import { RESULT_COPY as COPY } from "./copy";
import { FeelCue } from "./FeelCue";
import { JUMP_SCROLL_MARGIN, JumpHeading } from "./JumpHeading";
import { filmBetterOf, jumpId, leadLine } from "./select";
import { VerdictCard } from "./VerdictCard";

/** The low band's one film-better line: the first hint's detail, then its filming-guide link. */
function FilmBetterLine({ result, fault }: { result: AnalysisResult; fault: FaultItem }) {
  const config = useConfig();
  const hint = filmBetterOf(result, fault);
  if (hint === null) return null;
  const step = guideStepNumber(hint.guide_step, config.data?.guide_steps);
  return (
    <p data-slot="film-better" className="mt-2 type-body text-ink">
      {hint.detail ? <span className="mr-2">{hint.detail}</span> : null}
      <Link
        href={COPY.guideHref(hint.guide_step)}
        className="inline-flex min-h-11 items-center type-label-strong text-clay underline-offset-2 hover:underline"
      >
        {COPY.guideLink(step)}
      </Link>
    </p>
  );
}

/**
 * One verified fault (Story 4.7): the coach lead with its band phrase (plus the film-better line on
 * a low band), the verdict card and the feel cue.
 */
export function VerdictSection({ result, fault, time }: { result: AnalysisResult; fault: FaultItem; time: string }) {
  return (
    <section data-slot="verdict" data-fault={fault.key} aria-label={fault.label} className={cn("flex min-w-0 flex-col gap-5", JUMP_SCROLL_MARGIN)}>
      <JumpHeading id={jumpId("verdict", fault.key)}>{COPY.jumpWithFault(COPY.jump.verdict, fault.label)}</JumpHeading>
      <CoachMessage time={time}>
        <p data-slot="verdict-lead" className="type-coach-lead-mobile md:type-coach-lead">
          {leadLine(fault)}
        </p>
        <FilmBetterLine result={result} fault={fault} />
      </CoachMessage>
      <VerdictCard result={result} fault={fault} />
      <FeelCue result={result} fault={fault} />
    </section>
  );
}
