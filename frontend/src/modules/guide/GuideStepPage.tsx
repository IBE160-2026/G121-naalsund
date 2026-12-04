import Link from "next/link";

import { cn } from "@/lib/utils";
import type { GuideStep } from "@/shared/api";
import { buttonVariants } from "@/shared/ui";

import { GUIDE_COPY, GUIDE_STEP_COPY } from "./copy";
import { GuideShellHeader } from "./GuideShellHeader";
import { ACTION_LINK } from "./layout";
import { PlacementDiagram } from "./PlacementDiagram";
import { GUIDE_HREF, GUIDE_STEPS, guideStepHref, guideStepNumber, READY_TO_FILM_HREF } from "./slugs";
import { StepDots } from "./StepDots";

/**
 * `/guide/{slug}` (UX-DR37, UX-DR43): "Step n of 6" in clay, the rule as the headline, the
 * placement diagram card, the reason, six step dots, then Back (secondary) and Next step (the one
 * primary) side by side at the end of the column. Back on step 1 goes to the overview; on step 6
 * the primary reads "I'm ready to film" and goes to New swing. The root's `id` is the slug (AR-28).
 */
export function GuideStepPage({ slug }: { slug: GuideStep }) {
  const n = guideStepNumber(slug);
  const total = GUIDE_STEPS.length;
  const copy = GUIDE_STEP_COPY[slug];
  const backHref = n === 1 ? GUIDE_HREF : guideStepHref(GUIDE_STEPS[n - 2]);
  const last = n === total;
  const nextHref = last ? READY_TO_FILM_HREF : guideStepHref(GUIDE_STEPS[n]);
  return (
    <article id={slug} data-slot="guide-step" className="flex flex-1 flex-col gap-6">
      <GuideShellHeader backHref={GUIDE_HREF} />
      <div className="flex flex-col gap-2">
        <p className="type-label-strong text-clay">{GUIDE_COPY.stepOf(n, total)}</p>
        <h1 className="type-screen-headline-mobile text-ink">{copy.rule}</h1>
      </div>
      <div data-slot="placement-card" className="rounded-lg border border-hairline bg-card p-4">
        <PlacementDiagram />
      </div>
      <p className="type-body text-ink-2">{copy.reason}</p>
      <StepDots current={n} total={total} />
      <div data-slot="step-actions" className="mt-auto flex items-stretch gap-3 pt-6">
        <Link href={backHref} className={cn(buttonVariants({ variant: "secondary" }), ACTION_LINK)}>
          {GUIDE_COPY.back}
        </Link>
        <Link href={nextHref} className={cn(buttonVariants({ variant: "primary" }), ACTION_LINK, "min-w-0 flex-1")}>
          {last ? GUIDE_COPY.ready : GUIDE_COPY.next}
        </Link>
      </div>
    </article>
  );
}
