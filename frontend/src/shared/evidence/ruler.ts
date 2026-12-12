// Threshold ruler positions (Story 4.5; DESIGN.md Threshold ruler). Positions only: every label is
// an engine display string (`MeasurementRuler`), so nothing here formats a number (AD-9).
import type { MeasurementRuler } from "@/shared/api";

/** A value's place on the ruler, 0 (start, the non-fault end) to 1 (end, the fault-side end), clamped. */
export function rulerPos(v: number, ruler: Pick<MeasurementRuler, "start" | "end">): number {
  const span = ruler.end.value - ruler.start.value;
  if (span === 0 || !Number.isFinite(span)) return 0;
  const pos = (v - ruler.start.value) / span;
  return Math.min(1, Math.max(0, pos));
}

export type RulerGeometry = {
  /** The teal fill from `pos(0)` to `pos(value)`: its left edge and width, as fractions. */
  fill: { left: number; width: number };
  /** The value marker. */
  marker: number;
  /** The ink tick at the rule (fault) threshold. */
  fault: number;
  /** The tick at the potential threshold, only for a measurement whose fault is `possible`. */
  potential: number | null;
};

/** Where the fill, marker and ticks sit for one measurement. */
export function rulerGeometry(ruler: MeasurementRuler, value: number, possible: boolean): RulerGeometry {
  const zero = rulerPos(0, ruler);
  const marker = rulerPos(value, ruler);
  return {
    fill: { left: Math.min(zero, marker), width: Math.abs(marker - zero) },
    marker,
    fault: rulerPos(ruler.fault.value, ruler),
    potential: possible ? rulerPos(ruler.potential.value, ruler) : null,
  };
}
