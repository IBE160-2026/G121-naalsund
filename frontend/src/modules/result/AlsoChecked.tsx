import { cn } from "@/lib/utils";
import type { AnalysisResult, FaultItem } from "@/shared/api";
import { CitePin, ConfidenceBand } from "@/shared/evidence";
import { StatusChip } from "@/shared/ui";

import { RESULT_COPY as COPY } from "./copy";
import { JUMP_HEADING, JUMP_SCROLL_MARGIN } from "./JumpHeading";
import { alsoCheckedRowOf, jumpId, otherFaults } from "./select";

function AlsoCheckedRow({ result, fault, first }: { result: AnalysisResult; fault: FaultItem; first: boolean }) {
  const row = alsoCheckedRowOf(result, fault);
  const possible = fault.outcome === "possible";
  return (
    <li
      data-slot="also-checked-row"
      data-fault={fault.key}
      data-outcome={fault.outcome}
      className={cn("flex min-w-0 flex-col gap-1.5 py-3", !first && "border-t border-hairline")}
    >
      <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-2">
        <p className="min-w-0 type-label-strong break-words text-ink">{fault.label}</p>
        <StatusChip variant={possible ? "possible" : "not-found"}>
          {possible ? COPY.status.possible : COPY.status.notFound}
        </StatusChip>
        {row.band !== null ? <ConfidenceBand level={row.band} /> : null}
        {row.pinKey !== null ? <CitePin evidenceKey={row.pinKey} /> : null}
      </div>
      {row.line !== null ? (
        <p data-slot="also-checked-line" className="type-meta break-words text-ink-2">
          {row.line}
        </p>
      ) : null}
    </li>
  );
}

/**
 * "Also checked" (Story 4.9; DESIGN.md Also checked): every fault the engine checked that is not
 * verified, in result order, each with its status chip, the deciding measurement's band, its pin and
 * one ink-2 line. No such fault → no section.
 */
export function AlsoChecked({ result }: { result: AnalysisResult }) {
  const faults = otherFaults(result);
  if (faults.length === 0) return null;
  return (
    <section data-slot="also-checked" aria-label={COPY.alsoChecked} className={cn("flex min-w-0 flex-col", JUMP_SCROLL_MARGIN)}>
      <div
        data-slot="also-checked-card"
        className="flex min-w-0 flex-col rounded-md border border-hairline bg-card px-4 pt-4 pb-1"
      >
        <div className="flex min-w-0 flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
          <h2 id={jumpId("also-checked")} tabIndex={-1} className={cn("type-card-title-sm text-ink", JUMP_HEADING)}>
            {COPY.alsoChecked}
          </h2>
          <p data-slot="also-checked-count" className="ml-auto type-meta text-ink-2">
            {COPY.otherFaults(faults.length)}
          </p>
        </div>
        <ul className="mt-1 flex min-w-0 flex-col">
          {faults.map((fault, i) => (
            <AlsoCheckedRow key={fault.key} result={result} fault={fault} first={i === 0} />
          ))}
        </ul>
      </div>
    </section>
  );
}
