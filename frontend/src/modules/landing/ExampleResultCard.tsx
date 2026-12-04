import { EvidencePin } from "@/shared/evidence";
import { CoachMark } from "@/shared/layout";

import { EXAMPLE_COPY as COPY } from "./copy";
import { EvidencePinIcon, LockIcon, SendIcon } from "./icons";
import { KeyFrame } from "./illustrations/KeyFrame";
import { MeasurementCard } from "./MeasurementCard";

export const EXAMPLE_LABEL_ID = "example-result-label";

function Frame({ n, caption, label, variant }: { n: number; caption: string; label: string; variant: "address" | "impact" }) {
  return (
    <figure className="flex min-w-0 flex-col gap-2">
      <div className="relative overflow-hidden rounded-frame">
        <KeyFrame variant={variant} label={label} />
        <EvidencePin n={n} className="absolute top-2 left-2" />
      </div>
      <figcaption className="type-frame-label text-ink">{caption}</figcaption>
    </figure>
  );
}

/**
 * The hero's example result (UX-DR44): a picture of a result, not a result. Nothing inside is a
 * control: the composer and the pins are plain elements (the composer box is hidden from assistive
 * tech), so Tab goes straight past the card. The only element on the site with `shadow-hero`.
 */
export function ExampleResultCard() {
  return (
    <section
      aria-labelledby={EXAMPLE_LABEL_ID}
      data-slot="example-result"
      className="@container w-full max-w-[720px] min-w-0 overflow-hidden rounded-lg border border-hairline bg-card shadow-hero"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-hairline px-6 py-3">
        <p className="type-page-title-mobile text-ink">{COPY.date}</p>
        <p id={EXAMPLE_LABEL_ID} className="rounded-full bg-paper-2 px-3 py-1 type-label-sm text-ink-2">
          {COPY.label}
        </p>
      </div>
      <div className="grid @min-[640px]:grid-cols-[minmax(0,1fr)_336px]">
        <div className="flex min-w-0 flex-col gap-4 p-6">
          <p className="flex items-center gap-2">
            <CoachMark />
            <span className="type-coach-name text-clay">{COPY.coach}</span>
            <span className="type-meta text-ink-2">{COPY.time}</span>
          </p>
          <p className="type-coach-lead-mobile text-ink">{COPY.lead}</p>
          <p className="type-coach-body text-ink">
            {COPY.bodyBefore}
            <span className="measure-in-serif font-semibold text-evidence-teal">{COPY.measure}</span>
            <sup className="type-pin text-evidence-teal">{COPY.pin}</sup>
            {COPY.bodyAfter}
          </p>
          <div className="flex gap-2">
            <span aria-hidden="true" className="type-quote-mark-mobile leading-none text-clay">
              “
            </span>
            <p className="type-feel-cue-mobile text-ink">{COPY.feelCue}</p>
          </div>
          <div className="mt-auto flex flex-col gap-3 pt-2">
            <div
              aria-hidden="true"
              data-slot="pretend-composer"
              className="flex h-[46px] items-center justify-between gap-2 rounded-full border-[1.2px] border-ink bg-card pr-[9px] pl-5"
            >
              <span className="truncate type-body text-ink-2">{COPY.composer}</span>
              <SendIcon />
            </div>
            <p className="flex items-center gap-2 type-meta text-ink-2">
              <LockIcon />
              {COPY.grounding}
            </p>
          </div>
        </div>
        <div className="flex min-w-0 flex-col gap-4 border-t border-hairline bg-paper p-6 @min-[640px]:border-t-0 @min-[640px]:border-l">
          <p className="flex items-center gap-2">
            <EvidencePinIcon />
            <span className="type-page-title-mobile text-ink">{COPY.evidence}</span>
            <span className="ml-auto type-pin text-evidence-teal">{COPY.pins}</span>
          </p>
          <div className="grid grid-cols-2 gap-4">
            <Frame n={1} caption={COPY.address} label={COPY.addressFrame} variant="address" />
            <Frame n={2} caption={COPY.impact} label={COPY.impactFrame} variant="impact" />
          </div>
          <MeasurementCard tone="tint" />
        </div>
      </div>
    </section>
  );
}
