// The six filming-guide step slugs, in guide order. They mirror `rules.yaml` `guide_steps`, exposed
// in OpenAPI as the `GuideStep` enum; `slugs.test.ts` checks this list against the committed
// `frontend/openapi.json` (same values, same order), so a renamed slug fails the build (AR-28, AR-32).
import type { GuideStep } from "@/shared/api";

export const GUIDE_STEPS = [
  "view",
  "position",
  "distance",
  "frame-rate",
  "framing",
  "one-swing-light",
] as const satisfies readonly GuideStep[];

// Compile-time: every `GuideStep` in the generated schema is in the list.
type MissingSlug = Exclude<GuideStep, (typeof GUIDE_STEPS)[number]>;
const everySlugListed: [MissingSlug] extends [never] ? true : never = true;
void everySlugListed;

export const GUIDE_HREF = "/guide";

/** Where "I'm ready to film" leads (the protected New swing page). */
export const READY_TO_FILM_HREF = "/swing/new";

export function isGuideStep(slug: string): slug is GuideStep {
  return (GUIDE_STEPS as readonly string[]).includes(slug);
}

export function guideStepHref(slug: GuideStep): string {
  return `${GUIDE_HREF}/${slug}`;
}

/** The step's 1-based position in the guide (the step number is the slug's position, AR-28). */
export function guideStepNumber(slug: GuideStep): number {
  return GUIDE_STEPS.indexOf(slug) + 1;
}
