import Link from "next/link";

import { cn } from "@/lib/utils";
import { buttonVariants } from "@/shared/ui";

import { GUIDE_HREF, HERO_COPY as COPY, SIGNUP_HREF } from "./copy";
import { ExampleResultCard } from "./ExampleResultCard";
import { BAND_INNER, BAND_PADDING, LANDING_CTA } from "./layout";

/**
 * Hero (UX-DR44): headline, body, the clay "Create account", the secondary "Read the filming guide"
 * and the meta line; the example result sits to the right from 1024px and under the text below it.
 */
export function Hero() {
  return (
    <div data-slot="hero" className={cn(BAND_INNER, BAND_PADDING, "pt-5 lg:pt-[56px]")}>
      <div className="flex flex-col gap-8 lg:flex-row lg:items-start lg:gap-10">
        <div className="flex min-w-0 flex-col gap-6 lg:min-w-[360px] lg:flex-1 lg:pt-7">
          <h1 className="type-display-section text-ink lg:type-display-hero">{COPY.title}</h1>
          <p className="type-body-lg text-ink-2">{COPY.body}</p>
          <div className="flex flex-col gap-3 md:flex-row md:flex-wrap md:gap-4">
            <Link href={SIGNUP_HREF} className={cn(buttonVariants({ variant: "primary" }), LANDING_CTA, "w-full md:w-auto")}>
              {COPY.createAccount}
            </Link>
            <Link
              href={GUIDE_HREF}
              className={cn(buttonVariants({ variant: "secondary" }), LANDING_CTA, "w-full md:w-auto")}
            >
              {COPY.guide}
            </Link>
          </div>
          <p className="type-meta text-ink-2">{COPY.meta}</p>
        </div>
        <ExampleResultCard />
      </div>
    </div>
  );
}
