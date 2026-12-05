import type { AnalysisResult, FaultItem } from "@/shared/api";
import { CitedValue, CitePin, ConfidenceBand } from "@/shared/evidence";

import { RESULT_COPY as COPY } from "./copy";
import { cardValueOf } from "./select";

/**
 * The verdict card (DESIGN.md Verdict card, Story 4.7): card fill, hairline border, `rounded-md`.
 * From `md` up split by a vertical hairline, below it stacked with a horizontal one. Left: "Verified
 * fault", the fault name and its band. Right (when the deciding measurement has its evidence item):
 * the pin and measurement label, then the value as a cited button holding only inline elements —
 * the 46px teal value, the unit line in ink 2 and "rule: …" in mono meta.
 */
export function VerdictCard({ result, fault }: { result: AnalysisResult; fault: FaultItem }) {
  const value = cardValueOf(result, fault);
  return (
    <div
      data-slot="verdict-card"
      className="flex min-w-0 flex-col rounded-md border border-hairline bg-card md:flex-row"
    >
      <div data-slot="verdict-card-fault" className="flex min-w-0 flex-1 flex-col gap-2 p-5">
        <p className="type-meta text-ink-2">{COPY.verifiedFault}</p>
        <p className="type-fault-name break-words text-ink">{fault.label}</p>
        {fault.band !== null ? <ConfidenceBand level={fault.band} /> : null}
      </div>
      {value !== null ? (
        <div
          data-slot="verdict-card-value"
          className="flex min-w-0 flex-1 flex-col gap-2 border-t border-hairline p-5 md:border-t-0 md:border-l"
        >
          <p className="flex min-w-0 items-center gap-2">
            <CitePin evidenceKey={value.key} />
            <span className="type-label-strong break-words text-ink">{value.label}</span>
          </p>
          <CitedValue evidenceKey={value.key} className="gap-1">
            <span data-slot="verdict-value" className="type-measure-card leading-none break-all text-evidence-teal">
              {value.value}
            </span>
            {value.unitLine ? (
              <span data-slot="verdict-unit" className="type-label text-ink-2">
                {value.unitLine}
              </span>
            ) : null}
            <span data-slot="verdict-rule" className="type-meta font-mono text-ink-2">
              {COPY.rule(value.rule)}
            </span>
          </CitedValue>
        </div>
      ) : null}
    </div>
  );
}
