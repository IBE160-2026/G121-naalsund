import { ChevronRight } from "lucide-react";
import Link from "next/link";

import { cn } from "@/lib/utils";
import { buttonVariants } from "@/shared/ui";

import { GUIDE_COPY, GUIDE_STEP_COPY } from "./copy";
import { GuideShellHeader } from "./GuideShellHeader";
import { ACTION_LINK } from "./layout";
import { GUIDE_STEPS, guideStepHref, READY_TO_FILM_HREF } from "./slugs";

/**
 * `/guide` (UX-DR37, FR-4): the title, six numbered rows (each one link to its step, `id` = slug),
 * the right-handed meta line and the one primary "I'm ready to film" at the end of the column.
 * Static content; only the shell-header registration is a client island.
 */
export function GuideOverview() {
  return (
    <div data-slot="guide-overview" className="flex flex-1 flex-col gap-6">
      <GuideShellHeader />
      <div className="flex flex-col gap-1">
        <h1 className="type-page-title-mobile text-ink md:type-page-title">{GUIDE_COPY.title}</h1>
        <p className="type-meta text-ink-2">{GUIDE_COPY.meta}</p>
      </div>
      <div className="flex flex-col gap-4">
        <ol className="flex flex-col gap-3">
          {GUIDE_STEPS.map((slug, i) => (
            <li key={slug}>
              <Link
                id={slug}
                href={guideStepHref(slug)}
                className="flex min-h-11 items-center gap-3 rounded-sm border border-hairline bg-card px-3 py-3 text-ink"
              >
                <span
                  aria-hidden="true"
                  data-slot="step-number"
                  className="flex size-6 shrink-0 items-center justify-center rounded-full bg-paper-2 type-mono-meta font-semibold text-ink"
                >
                  {i + 1}
                </span>
                <span className="min-w-0 flex-1 type-step-name font-medium">{GUIDE_STEP_COPY[slug].rule}</span>
                <ChevronRight aria-hidden="true" className="size-4 shrink-0 text-ink-2" />
              </Link>
            </li>
          ))}
        </ol>
        <p className="type-mono-meta text-ink-2">{GUIDE_COPY.rightHanded}</p>
      </div>
      <div className="mt-auto flex flex-col pt-6">
        <Link
          href={READY_TO_FILM_HREF}
          className={cn(buttonVariants({ variant: "primary" }), ACTION_LINK, "w-full md:w-auto md:self-start")}
        >
          {GUIDE_COPY.ready}
        </Link>
      </div>
    </div>
  );
}
