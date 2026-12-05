"use client";

import type { AnalysisResult, FaultItem } from "@/shared/api";
import { CitedValue, CitePin, ConfidenceBand, type EvidenceEntry, EvidenceEntryBox, useEvidence } from "@/shared/evidence";

import { RESULT_COPY as COPY } from "./copy";
import { cardValueOf, verdictFrameKeysOf } from "./select";
import { usePhoneLayout } from "./usePhoneLayout";

type FrameEntry = Extract<EvidenceEntry, { kind: "pin" }>;

/**
 * The phone verdict card's key-frame thumbnails (Story 4.11): the registered Evidence model's frame
 * entries for `verdictFrameKeysOf` (missing ones skipped, never a placeholder), each drawn with the
 * tray's `EvidenceEntryBox` (pin in the corner, caption, cited outline, dashed fallback) and opening
 * the enlarged frame sheet. Phone only (not rendered, and `md:hidden`, from `md` up); nothing
 * without a model or frame entries.
 */
function VerdictThumbnails({ result, fault }: { result: AnalysisResult; fault: FaultItem }) {
  const phone = usePhoneLayout();
  const { model, selected, select, openFrame } = useEvidence();
  if (!phone) return null;
  const entries = model?.entries ?? [];
  const frames = verdictFrameKeysOf(result, fault)
    .map((key) => entries.find((e): e is FrameEntry => e.kind === "pin" && e.key === key && e.frame !== undefined))
    .filter((e): e is FrameEntry => e !== undefined);
  if (frames.length === 0) return null;
  return (
    <div
      data-slot="verdict-thumbnails"
      className="flex shrink-0 items-start gap-2 px-5 pb-5 @min-[332px]:pt-5 @min-[332px]:pl-0 md:hidden"
    >
      {frames.map((entry) => (
        <EvidenceEntryBox
          key={entry.key}
          entry={entry}
          selected={entry.key === selected}
          onSelect={select}
          onOpenFrame={openFrame}
          className="min-h-11 w-20 min-w-11 shrink-0"
        />
      ))}
    </div>
  );
}

/**
 * The verdict card (DESIGN.md Verdict card, Story 4.7): card fill, hairline border, `rounded-md`.
 * From `md` up split by a vertical hairline, below it stacked with a horizontal one. Left: "Verified
 * fault", the fault name and its band. Right (when the deciding measurement has its evidence item):
 * the pin and measurement label, then the value as a cited button holding only inline elements —
 * the teal value (40px below `md`, 46px from it), the unit line in ink 2 and "rule: …" in mono meta.
 * Below `md` the fault's two key-frame thumbnails sit beside that column (Story 4.11), wrapping
 * under it when the card is too narrow (320px).
 */
export function VerdictCard({ result, fault }: { result: AnalysisResult; fault: FaultItem }) {
  const value = cardValueOf(result, fault);
  return (
    <div
      data-slot="verdict-card"
      className="@container flex min-w-0 flex-wrap rounded-md border border-hairline bg-card md:flex-row md:flex-nowrap"
    >
      <div data-slot="verdict-card-main" className="flex min-w-0 grow basis-36 flex-col md:contents">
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
              <span
                data-slot="verdict-value"
                className="type-measure-mobile leading-none break-all text-evidence-teal md:type-measure-card"
              >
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
      <VerdictThumbnails result={result} fault={fault} />
    </div>
  );
}
