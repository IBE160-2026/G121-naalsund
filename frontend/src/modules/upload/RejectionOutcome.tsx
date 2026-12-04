"use client";

import Link from "next/link";

import { type ReasonItem, useConfig } from "@/shared/api";
import { CoachMessage } from "@/shared/conversation";
import { buttonVariants } from "@/shared/ui";

import { OUTCOME_COPY as COPY } from "./copy";
import { guideStepNumber } from "./outcome";

/** The ink-2 × mark at the start of a reason row (mockup 05-other-pages, 18px). */
function CrossMark() {
  return (
    <svg viewBox="0 0 18 18" width={18} height={18} aria-hidden="true" focusable="false" className="mt-0.5 shrink-0">
      <path d="M4 4 L14 14 M14 4 L4 14" className="fill-none stroke-ink-2" strokeWidth={1.5} strokeLinecap="round" />
    </svg>
  );
}

/**
 * One rejection reason row (DESIGN.md "Rejection reason row"): the server's `label` and `detail`,
 * and a clay link to the reason's guide step. The step number is the slug's position in
 * `/api/config` `guide_steps`; until that loads the link reads "Filming guide ›".
 */
function ReasonRow({ reason, guideSteps }: { reason: ReasonItem; guideSteps: readonly string[] | undefined }) {
  const step = guideStepNumber(reason.guide_step, guideSteps);
  return (
    <li
      data-slot="rejection-reason"
      className="flex min-w-0 gap-3 rounded-md border border-hairline bg-card px-4 py-3"
    >
      <CrossMark />
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="type-label-strong text-ink">{reason.label}</span>
        <span data-slot="rejection-reason-detail" className="break-words type-label text-ink-2">
          {reason.detail}
        </span>
        <Link
          href={`/guide/${reason.guide_step}`}
          className="inline-flex min-h-11 items-center self-start type-label-strong text-clay underline-offset-2 hover:underline"
        >
          {COPY.guideLink(step)}
        </Link>
      </div>
    </li>
  );
}

/**
 * The rejection outcome (UX-DR34): "Cannot analyse", the count line, one row per reason, a primary
 * "Film again" and the library footer. No verdict, no band, no composer.
 */
export function RejectionOutcome({ reasons, time }: { reasons: readonly ReasonItem[]; time: string }) {
  const config = useConfig();
  const guideSteps = config.data?.guide_steps;
  return (
    <div data-slot="rejection-outcome" className="flex min-w-0 flex-col gap-6">
      <CoachMessage time={time}>
        <h2 className="font-serif text-[30px] leading-[38px] font-medium text-ink">{COPY.rejectionTitle}</h2>
        <p className="mt-2">{COPY.rejectionLead(reasons.length)}</p>
      </CoachMessage>
      <ul role="list" data-slot="rejection-reasons" className="flex min-w-0 flex-col gap-3.5">
        {reasons.map((reason, i) => (
          <ReasonRow key={`${reason.code}-${i}`} reason={reason} guideSteps={guideSteps} />
        ))}
      </ul>
      <div className="flex flex-col items-stretch gap-3 md:items-start">
        <Link href={COPY.filmAgainHref} className={buttonVariants({ variant: "primary" })}>
          {COPY.filmAgain}
        </Link>
        <p data-slot="rejection-footer" className="text-center type-meta text-ink-2 md:text-left">
          {COPY.rejectionFooter}
        </p>
      </div>
    </div>
  );
}
