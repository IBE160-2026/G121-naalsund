import { cn } from "@/lib/utils";

import { MEASUREMENT_COPY as COPY } from "./copy";
import { EvidencePin } from "./EvidencePin";
import { MeasurementValue } from "./MeasurementValue";
import type { EvidenceMeasurement } from "./model";
import { ThresholdRuler } from "./ThresholdRuler";
import { useLitPulse } from "./useMedia";

type MeasurementCardProps = {
  measurement: EvidenceMeasurement;
  /** The card is the selected entry (a pin or citation activated it). */
  selected?: boolean;
  /** The latest coach answer cites it (Story 6.6): the teal outline, `data-lit` and one short pulse. */
  lit?: boolean;
  /** Panel/drawer: the 52px hero value; tray: the 40px value. */
  size?: "hero" | "card";
  className?: string;
};

/**
 * The measurement card (DESIGN.md Measurement card): evidence tint with a teal border, the pin and
 * the measurement name, the value (unit line in ink 2), the threshold ruler and the band. A
 * result stored before the ruler existed shows its full display and band, without ruler. The rule
 * is stated in text for screen readers; the ruler itself is decorative.
 */
export function MeasurementCard({
  measurement: m,
  selected = false,
  lit = false,
  size = "hero",
  className,
}: MeasurementCardProps) {
  const ruler = m.ruler;
  const pulse = useLitPulse();
  return (
    <section
      data-slot="measurement-card"
      data-entry={m.key}
      data-lit={lit || undefined}
      aria-label={m.label}
      aria-current={selected ? "true" : undefined}
      className={cn(
        "flex flex-col gap-4 rounded-md border-[1.2px] border-evidence-teal bg-evidence-tint p-5",
        (selected || lit) && "outline-2 outline-offset-2 outline-evidence-teal",
        lit && pulse,
        className,
      )}
    >
      <div className="flex items-center gap-2">
        <EvidencePin n={m.n} />
        <h3 className="type-row-title text-ink">{m.label}</h3>
      </div>
      {ruler ? (
        <MeasurementValue display={ruler.value_display} unitLine={ruler.unit_line} band={m.band} size={size}>
          <p className="sr-only">{COPY.ruleSentence(m.ruleDisplay)}</p>
          <ThresholdRuler ruler={ruler} value={m.value} possible={m.possible} />
        </MeasurementValue>
      ) : (
        <>
          <MeasurementValue display={m.display} band={m.band} size="row" />
          <p className="sr-only">{COPY.ruleSentence(m.ruleDisplay)}</p>
        </>
      )}
    </section>
  );
}
