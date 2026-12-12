import Link from "next/link";

import { GUIDE_HREF, GUIDE_STEPS, GUIDE_STEP_COPY } from "@/modules/guide";

import { NEW_SWING_COPY as COPY } from "./copy";

/**
 * The coach's checklist (mockups 02/03-upload): the six filming-guide rules in guide order, from the
 * guide slice (one source for the copy), then a link to the full guide.
 */
export function Checklist() {
  return (
    <div data-slot="checklist" className="flex flex-col gap-3">
      <ol aria-label={COPY.checklistLabel} className="flex flex-col gap-2">
        {GUIDE_STEPS.map((slug, i) => (
          <li key={slug} className="flex items-start gap-3 type-body text-ink">
            <span
              aria-hidden="true"
              className="flex size-[22px] shrink-0 items-center justify-center rounded-full border border-hairline bg-card type-label-sm text-ink-2"
            >
              {i + 1}
            </span>
            <span className="min-w-0">{GUIDE_STEP_COPY[slug].rule}</span>
          </li>
        ))}
      </ol>
      <Link
        href={GUIDE_HREF}
        className="inline-flex min-h-11 items-center self-start type-body text-ink underline underline-offset-2"
      >
        {COPY.guideLink}
      </Link>
    </div>
  );
}
