import type { ReactNode } from "react";

import { cn } from "@/lib/utils";
import { ConfidenceBand } from "@/shared/evidence";
import { CoachMark } from "@/shared/layout";

import { HONESTY_COPY as COPY, WHEN_IT_SAYS_NO_ID } from "./copy";
import { CrossIcon, LockIcon } from "./icons";
import { BAND_INNER, BAND_PADDING, SECTION_BODY, SECTION_TITLE } from "./layout";

const TITLE_ID = "when-it-says-no-title";

function CoachLine() {
  return (
    <p className="flex items-center gap-2">
      <CoachMark />
      <span className="type-coach-name text-clay">{COPY.coach}</span>
    </p>
  );
}

function HonestyCard({ children, slot }: { children: ReactNode; slot: string }) {
  return (
    <li data-slot={slot} className="flex min-w-0 flex-col gap-4 rounded-md border border-hairline bg-card p-6">
      {children}
    </li>
  );
}

/**
 * The unverified observation card: dashed ink-2 outline (5 4) on paper. Drawn as an SVG rect over
 * the box, since a CSS dashed border cannot set the dash pattern (as in the shared Placeholder).
 */
function UnverifiedCard() {
  return (
    <div data-slot="unverified-card" className="relative flex flex-col gap-2 rounded-sm bg-paper p-4">
      <svg
        aria-hidden="true"
        focusable="false"
        className="pointer-events-none absolute top-[0.6px] left-[0.6px] size-[calc(100%-1.2px)] overflow-visible"
      >
        <rect
          width="100%"
          height="100%"
          rx={11.4}
          ry={11.4}
          strokeWidth={1.2}
          strokeDasharray="5 4"
          className="fill-none stroke-ink-2"
        />
      </svg>
      <p className="relative type-label-sm text-ink-2">{COPY.noFault.unverifiedLabel}</p>
      <p className="relative type-feel-cue-mobile text-ink">{COPY.noFault.unverified}</p>
      <ConfidenceBand level="low" className="relative" />
    </div>
  );
}

/** "When it can’t tell, it says so." — the three honesty cards, `#when-it-says-no` (UX-DR44). */
export function HonestySection() {
  return (
    <section
      id={WHEN_IT_SAYS_NO_ID}
      aria-labelledby={TITLE_ID}
      data-slot="when-it-says-no"
      className={cn("bg-paper", BAND_PADDING)}
    >
      <div className={cn(BAND_INNER, "flex flex-col gap-8")}>
        <div className="flex flex-col gap-3">
          <h2 id={TITLE_ID} className={SECTION_TITLE}>
            {COPY.title}
          </h2>
          <p className={SECTION_BODY}>{COPY.body}</p>
        </div>
        <ul className="grid gap-6 lg:grid-cols-3 lg:gap-10">
          <HonestyCard slot="cannot-analyse">
            <CoachLine />
            <h3 className="type-card-title-lg text-ink">{COPY.cannot.title}</h3>
            <p className="type-coach-body text-ink">{COPY.cannot.text}</p>
            <ul className="flex flex-col gap-3">
              {COPY.cannot.reasons.map(({ reason, step }) => (
                <li key={reason} className="flex items-start gap-2">
                  <CrossIcon />
                  <p className="flex flex-col gap-0.5">
                    <span className="type-step-name text-ink">{reason}</span>
                    <span className="type-label-strong text-ink-2">{step}</span>
                  </p>
                </li>
              ))}
            </ul>
          </HonestyCard>
          <HonestyCard slot="no-verified-fault">
            <CoachLine />
            <h3 className="type-card-title-lg text-ink">{COPY.noFault.title}</h3>
            <p className="type-coach-body text-ink">{COPY.noFault.text}</p>
            <UnverifiedCard />
          </HonestyCard>
          <HonestyCard slot="grounded-refusal">
            <h3 className="sr-only">{COPY.refusal.title}</h3>
            <p className="max-w-[248px] self-end rounded-lg bg-ink px-4 py-3 type-player-message text-ink-on-dark">
              {COPY.refusal.question}
            </p>
            <CoachLine />
            <p className="type-coach-body text-ink">{COPY.refusal.answer}</p>
            <p className="mt-auto flex items-center gap-2 border-t border-hairline pt-4 type-meta text-ink-2">
              <LockIcon />
              {COPY.refusal.grounding}
            </p>
          </HonestyCard>
        </ul>
      </div>
    </section>
  );
}
