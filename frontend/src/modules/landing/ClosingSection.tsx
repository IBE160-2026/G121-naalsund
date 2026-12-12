import Link from "next/link";

import { cn } from "@/lib/utils";
import { CoachMark } from "@/shared/layout";
import { buttonVariants } from "@/shared/ui";

import { CLOSING_COPY as COPY, SIGNUP_HREF } from "./copy";
import { BAND_INNER, LANDING_CTA } from "./layout";
import { MockModeLabel } from "./MockModeLabel";

const TITLE_ID = "closing-title";

/** The ink closing band (UX-DR44): headline, clay "Create account", privacy line, footer line. */
export function ClosingSection() {
  return (
    <section aria-labelledby={TITLE_ID} data-slot="closing" className="bg-ink">
      <div className={cn(BAND_INNER, "flex flex-col gap-6 pt-8 pb-7 lg:pt-[100px]")}>
        <div className="flex items-start gap-4">
          <CoachMark size={36} className="mt-1 hidden md:block lg:mt-2" />
          <h2 id={TITLE_ID} className="type-screen-headline-mobile text-ink-on-dark md:type-display-section">
            {COPY.title}
          </h2>
        </div>
        <p className="type-body-lg text-ink-on-dark-2">{COPY.body}</p>
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:gap-5">
          <Link href={SIGNUP_HREF} className={cn(buttonVariants({ variant: "primary" }), LANDING_CTA, "w-full md:w-auto md:px-8")}>
            {COPY.createAccount}
          </Link>
          <p className="type-meta text-ink-on-dark-2">{COPY.privacy}</p>
        </div>
        <div className="mt-8 flex flex-col gap-2 border-t border-keyframe-floor pt-6">
          <p className="type-meta text-ink-on-dark-2">{COPY.footer}</p>
          <MockModeLabel />
        </div>
      </div>
    </section>
  );
}
