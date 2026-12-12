import { cn } from "@/lib/utils";

import { LEGEND_COPY as COPY } from "./copy";
import { BAND_INNER, BAND_PADDING, SECTION_BODY, SECTION_TITLE } from "./layout";
import { MeasurementCard } from "./MeasurementCard";

export const LEGEND_TITLE_ID = "legend-title";

/** A short dashed stroke: the one legend sample of "inferred" (5 4 pattern). */
function DashedSample() {
  return (
    <svg viewBox="0 0 70 4" width={70} height={4} aria-hidden="true" focusable="false" data-slot="dashed-sample">
      <line x1={0} y1={2} x2={70} y2={2} strokeWidth={1.6} strokeDasharray="5 4" className="stroke-ink-2" />
    </svg>
  );
}

/** "The coach talks. The evidence stays pinned." (UX-DR44): the two voices and the dashed rule. */
export function LegendSection() {
  return (
    <section aria-labelledby={LEGEND_TITLE_ID} data-slot="legend" className={cn("bg-card", BAND_PADDING)}>
      <div className={cn(BAND_INNER, "grid gap-8 lg:grid-cols-[minmax(0,560px)_minmax(0,1fr)] lg:gap-10")}>
        <div className="flex flex-col gap-6">
          <h2 id={LEGEND_TITLE_ID} className={cn(SECTION_TITLE, "max-w-[560px]")}>
            {COPY.title}
          </h2>
          <p className={cn(SECTION_BODY, "max-w-[440px]")}>{COPY.body}</p>
          <dl className="grid grid-cols-[minmax(0,auto)_minmax(0,1fr)] items-center gap-x-6 gap-y-4 md:grid-cols-[160px_minmax(0,1fr)]">
            <dt className="type-coach-name text-clay">{COPY.rows.coach.term}</dt>
            <dd className="type-body text-ink">{COPY.rows.coach.text}</dd>
            <dt className="type-dose text-evidence-teal">{COPY.rows.measured.term}</dt>
            <dd className="type-body text-ink">{COPY.rows.measured.text}</dd>
            <dt>
              <DashedSample />
              <span className="sr-only">{COPY.rows.dashed.term}</span>
            </dt>
            <dd className="type-body text-ink">{COPY.rows.dashed.text}</dd>
          </dl>
        </div>
        <figure
          aria-label={COPY.illustration}
          data-slot="legend-illustration"
          className="flex min-w-0 flex-col gap-3"
        >
          <p aria-hidden="true" className="flex flex-col items-start gap-1 type-meta text-ink-2">
            {COPY.coachSays}
            <span className="ml-1 h-[14px] w-px bg-ink-2" />
          </p>
          <p className="type-coach-lead text-ink">
            {COPY.lineBefore}
            <span className="measure-in-serif font-semibold text-evidence-teal">{COPY.lineValue}</span>
            <sup className="type-pin text-evidence-teal">{COPY.linePin}</sup>
            {COPY.lineAfter}
          </p>
          <p aria-hidden="true" className="flex flex-col items-start gap-1 type-meta text-ink-2 md:ml-[200px]">
            <span className="ml-1 h-[14px] w-px bg-ink-2" />
            {COPY.measuredPinned}
          </p>
          <MeasurementCard tone="paper" className="w-full max-w-[520px]" />
        </figure>
      </div>
    </section>
  );
}
