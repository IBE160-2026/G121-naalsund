import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import { ConfidenceBand } from "./ConfidenceBand";
import type { ConfidenceLevel } from "./copy";

const SIZE = {
  /** The Evidence panel's cited card (52px). */
  hero: "type-measure-hero",
  /** A tray card (40px). */
  card: "type-measure-mobile",
  /** A disclosure row, or a full display without ruler. */
  row: "type-dose",
} as const;

export type MeasurementValueSize = keyof typeof SIZE;

type MeasurementValueProps = {
  /** The engine's display string, shown as is ("7%", or the full "7% of body height"). */
  display: string;
  /** The words after a short display ("of body height"), in ink 2. */
  unitLine?: string | null;
  /** Required: every measured value is shown with its band (UX-DR14), never without. */
  band: ConfidenceLevel;
  size: MeasurementValueSize;
  /** Drawn between the value and the band (the card's threshold ruler). */
  children?: ReactNode;
  className?: string;
};

/**
 * A measured value with its confidence band (Story 4.5): the value in mono teal, the unit line in
 * ink 2, anything passed as children (the ruler), then the band. `band` is a required prop, so no
 * measurement can be shown without it; the band is the measurement's own, displayed as is.
 */
export function MeasurementValue({ display, unitLine, band, size, children, className }: MeasurementValueProps) {
  return (
    <div data-slot="measurement-value" data-size={size} className={cn("flex flex-col gap-3", className)}>
      <p className={cn("flex flex-wrap items-baseline gap-x-3 gap-y-1", size === "hero" && "items-center")}>
        <span data-slot="measurement-display" className={cn("leading-none text-evidence-teal", SIZE[size])}>
          {display}
        </span>
        {unitLine ? (
          <span data-slot="measurement-unit" className="type-meta text-ink-2">
            {unitLine}
          </span>
        ) : null}
      </p>
      {children}
      <ConfidenceBand level={band} />
    </div>
  );
}
