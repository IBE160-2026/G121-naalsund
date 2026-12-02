import { cn } from "@/lib/utils";

import { ConfidenceBand } from "./ConfidenceBand";
import { MEASUREMENT_COPY as COPY } from "./copy";
import { Pin } from "./Pin";

/**
 * The threshold ruler (DESIGN.md): track, teal fill from 0 to the value (7 of 10), an ink tick at the
 * rule (4), a card marker with a teal ring at the value. One picture with a text label.
 */
export function ThresholdRuler({ withScale = false, className }: { withScale?: boolean; className?: string }) {
  return (
    <div role="img" aria-label={COPY.rulerLabel} data-slot="threshold-ruler" className={cn("flex flex-col gap-1", className)}>
      <div aria-hidden="true" className="relative h-[18px]">
        <span className="absolute inset-x-0 top-1/2 h-[2px] -translate-y-1/2 rounded-full bg-ruler-track" />
        <span className="absolute top-1/2 left-0 h-[4px] w-[70%] -translate-y-1/2 rounded-full bg-evidence-teal" />
        <span className="absolute top-0 left-[40%] h-[18px] w-[2px] -translate-x-1/2 bg-ink" />
        <span className="absolute top-1/2 left-[70%] size-[14px] -translate-x-1/2 -translate-y-1/2 rounded-full border-[3px] border-evidence-teal bg-card" />
      </div>
      {withScale ? (
        <div aria-hidden="true" className="relative h-[16px] type-mono-meta text-ink-2">
          <span className="absolute left-0">{COPY.ruler[0]}</span>
          <span className="absolute left-[40%] -translate-x-1/2 whitespace-nowrap">{COPY.ruler[1]}</span>
          <span className="absolute right-0">{COPY.ruler[2]}</span>
        </div>
      ) : null}
    </div>
  );
}

type MeasurementCardProps = {
  /** `tint` = the Evidence column's measurement card; `paper` = the legend's illustration. */
  tone: "tint" | "paper";
  className?: string;
};

/** Pin 3 "Hip movement toward the ball": 7% of body height, ruler and confidence: high. */
export function MeasurementCard({ tone, className }: MeasurementCardProps) {
  const paper = tone === "paper";
  return (
    <div
      data-slot="measurement-card"
      className={cn(
        "@container flex flex-col gap-3 rounded-md p-4",
        paper ? "border border-hairline bg-paper md:p-5" : "border-[1.2px] border-evidence-teal bg-evidence-tint",
        className,
      )}
    >
      <p className="flex items-center gap-2 type-label-strong text-ink">
        <Pin n={3} />
        {COPY.name}
      </p>
      <div className={cn("flex flex-col gap-4", paper && "@min-[480px]:flex-row @min-[480px]:items-end @min-[480px]:gap-7")}>
        <div className="flex items-end gap-3">
          <p className={cn("leading-none text-evidence-teal", paper ? "type-measure-hero" : "type-measure-card")}>
            {COPY.value}
          </p>
          <p className="flex flex-col type-meta text-ink-2">
            <span>{COPY.unit}</span>
            <span>{COPY.span}</span>
          </p>
        </div>
        <ThresholdRuler withScale={paper} className="min-w-0 flex-1" />
      </div>
      <ConfidenceBand level="high" />
    </div>
  );
}
