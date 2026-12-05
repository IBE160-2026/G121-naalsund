import type { CSSProperties } from "react";

import { cn } from "@/lib/utils";
import type { MeasurementRuler } from "@/shared/api";

import { MEASUREMENT_COPY as COPY } from "./copy";
import { rulerGeometry } from "./ruler";

const pct = (f: number) => `${(f * 100).toFixed(2)}%`;
const at = (f: number): CSSProperties => ({ left: pct(f) });

/** A tick label centred on its tick, kept inside the ruler near either end. */
function tickLabelClass(pos: number) {
  if (pos < 0.12) return "translate-x-0";
  if (pos > 0.88) return "-translate-x-full";
  return "-translate-x-1/2";
}

type ThresholdRulerProps = {
  ruler: MeasurementRuler;
  /** The measured value (positions only). */
  value: number;
  /** The measurement's fault is `possible`: also tick the potential threshold. */
  possible: boolean;
  className?: string;
};

/**
 * The threshold ruler (DESIGN.md Threshold ruler): the ruler-track line, the teal fill from 0 to the
 * value, an ink tick at the rule threshold labelled "rule …", for a possible fault a tick at the
 * potential threshold, and a card-filled marker with a 3px teal ring at the value. Mono end labels
 * under the track. Every label is an engine display string; the ruler only positions them.
 * Decorative: the card states the value and the rule in text.
 */
export function ThresholdRuler({ ruler, value, possible, className }: ThresholdRulerProps) {
  const g = rulerGeometry(ruler, value, possible);
  return (
    <div data-slot="threshold-ruler" aria-hidden="true" className={cn("relative h-[58px] w-full", className)}>
      {g.potential !== null ? (
        <span
          data-slot="ruler-potential-label"
          className={cn("absolute top-0 type-mono-meta whitespace-nowrap text-ink-2", tickLabelClass(g.potential))}
          style={at(g.potential)}
        >
          {ruler.potential.display}
        </span>
      ) : null}
      <span
        data-slot="ruler-rule-label"
        className={cn("absolute top-0 type-mono-meta whitespace-nowrap text-ink-2", tickLabelClass(g.fault))}
        style={at(g.fault)}
      >
        {COPY.rule(ruler.fault.display)}
      </span>
      <span data-slot="ruler-track" className="absolute top-[28px] right-0 left-0 h-[2px] rounded-full bg-ruler-track" />
      <span
        data-slot="ruler-fill"
        data-left={g.fill.left}
        data-width={g.fill.width}
        className="absolute top-[27px] h-[4px] rounded-full bg-evidence-teal"
        style={{ left: pct(g.fill.left), width: pct(g.fill.width) }}
      />
      {g.potential !== null ? (
        <span
          data-slot="ruler-potential-tick"
          data-pos={g.potential}
          className="absolute top-[22px] h-[14px] w-[1.6px] -translate-x-1/2 bg-ink-2"
          style={at(g.potential)}
        />
      ) : null}
      <span
        data-slot="ruler-rule-tick"
        data-pos={g.fault}
        className="absolute top-[20px] h-[18px] w-[1.6px] -translate-x-1/2 bg-ink"
        style={at(g.fault)}
      />
      <span
        data-slot="ruler-marker"
        data-pos={g.marker}
        className="absolute top-[22px] size-[14px] -translate-x-1/2 rounded-full border-[3px] border-evidence-teal bg-card"
        style={at(g.marker)}
      />
      <span data-slot="ruler-start" className="absolute bottom-0 left-0 type-mono-meta text-ink-2">
        {ruler.start.display}
      </span>
      <span data-slot="ruler-end" className="absolute right-0 bottom-0 type-mono-meta text-ink-2">
        {ruler.end.display}
      </span>
    </div>
  );
}
