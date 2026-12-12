import { cn } from "@/lib/utils";

import { FAULTS_COPY as COPY } from "./copy";
import { KeyFrame, type KeyFrameVariant } from "./illustrations/KeyFrame";
import { BAND_INNER, BAND_PADDING, SECTION_BODY, SECTION_TITLE } from "./layout";

const TITLE_ID = "faults-title";

const FRAME: Record<(typeof COPY.faults)[number]["key"], KeyFrameVariant> = {
  "early-extension": "impact",
  "loss-of-posture": "posture",
  "over-the-top": "over-the-top",
};

/** Three fault tiles: key frame, name, mono teal measurement, clay drill (UX-DR44). */
export function FaultsSection() {
  return (
    <section aria-labelledby={TITLE_ID} data-slot="faults" className={cn("bg-card", BAND_PADDING)}>
      <div className={cn(BAND_INNER, "flex flex-col gap-8")}>
        <div className="flex flex-col gap-3">
          <h2 id={TITLE_ID} className={SECTION_TITLE}>
            {COPY.title}
          </h2>
          <p className={SECTION_BODY}>{COPY.body}</p>
        </div>
        <ul className="grid gap-8 md:grid-cols-2 lg:grid-cols-3 lg:gap-10">
          {COPY.faults.map((fault) => (
            <li key={fault.key} data-slot="fault-tile" className="flex min-w-0 items-start gap-6">
              <div className="w-[128px] shrink-0 overflow-hidden rounded-frame">
                <KeyFrame variant={FRAME[fault.key]} label={fault.frame} />
              </div>
              <div className="flex min-w-0 flex-col gap-3 pt-1">
                <h3 className="type-card-title-lg text-ink">{fault.name}</h3>
                <p className="flex flex-col type-mono-meta text-evidence-teal">
                  {fault.measure.map((line) => (
                    <span key={line}>{line}</span>
                  ))}
                </p>
                <p className="type-label text-clay">{fault.drill}</p>
                {"note" in fault ? <p className="type-meta text-ink-2">{fault.note}</p> : null}
              </div>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
