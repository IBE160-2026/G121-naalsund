"use client";

import { Check } from "lucide-react";

import { cn } from "@/lib/utils";
import { InlineMessage } from "@/shared/ui";

import { MEASUREMENT_COPY as COPY } from "./copy";
import { Disclosure } from "./Disclosure";
import { EvidenceEntryBox, LIT_BOX } from "./EvidenceEntryBox";
import { EvidencePin } from "./EvidencePin";
import { useEvidence } from "./EvidenceProvider";
import { MeasurementCard } from "./MeasurementCard";
import { MeasurementValue } from "./MeasurementValue";
import { useLitPulse } from "./useMedia";
import { citedMeasurement, type EvidenceEntry, type EvidenceMeasurement, type EvidenceResult } from "./model";

type EntriesProps = {
  entries: readonly EvidenceEntry[];
  selected: string | null;
  onSelect: (key: string) => void;
  onOpenFrame?: (key: string, opener: HTMLElement) => void;
  slot: string;
};

/** Key frames two per row (164px each at the panel's width, 16px gap). */
function FrameGrid({ entries, selected, onSelect, onOpenFrame, slot }: EntriesProps) {
  if (entries.length === 0) return null;
  return (
    <div data-slot={slot} className="grid grid-cols-2 items-start gap-4">
      {entries.map((entry) => (
        <EvidenceEntryBox
          key={entry.key}
          entry={entry}
          selected={entry.key === selected}
          onSelect={onSelect}
          onOpenFrame={onOpenFrame}
          className={entry.layout === "measurement" ? "col-span-2" : undefined}
        />
      ))}
    </div>
  );
}

/** The dashed-line legend: one dashed sample line and an ink-2 meta line per dashed role. */
export function DashedLegend({ items }: { items: readonly string[] }) {
  if (items.length === 0) return null;
  return (
    <ul data-slot="evidence-legend" className="-mt-2 flex flex-col gap-1">
      {items.map((item) => (
        <li key={item} className="flex items-center gap-2 type-meta text-ink-2">
          <svg aria-hidden="true" focusable="false" width="22" height="4" className="shrink-0 overflow-visible">
            <line x1="0" y1="2" x2="22" y2="2" className="stroke-ink-2" strokeWidth={1.6} strokeDasharray="4 3" />
          </svg>
          {item}
        </li>
      ))}
    </ul>
  );
}

type MoreProps = {
  others: readonly EvidenceMeasurement[];
  selected: string | null;
  onSelect: (key: string) => void;
};

/**
 * "n more measurements": collapsed, the other labels lower-cased; open, each with pin, value and
 * band. The list is stable (every measurement but the default cited one), so activating a row keeps
 * it (and keyboard focus) in place; the selected row is lit while the card shows it.
 */
function MoreMeasurements({ others, selected, onSelect }: MoreProps) {
  const { litPins } = useEvidence();
  const pulse = useLitPulse();
  if (others.length === 0) return null;
  return (
    <Disclosure
      slot="more-measurements"
      variant="filled"
      summary={(open) => (
        <span className="flex min-w-0 flex-col gap-0.5">
          <span className="type-row-title text-ink">{COPY.more(others.length)}</span>
          {open ? null : (
            <span data-slot="more-measurements-line" className="type-meta text-ink-2">
              {COPY.moreLine(others.map((m) => m.label))}
            </span>
          )}
        </span>
      )}
    >
      <ul className="flex flex-col gap-2">
        {others.map((m) => {
          const lit = litPins.includes(m.key);
          return (
            <li key={m.key}>
              <button
                type="button"
                data-slot="more-measurement"
                data-entry={m.key}
                data-lit={lit || undefined}
                aria-current={m.key === selected ? "true" : undefined}
                onClick={() => onSelect(m.key)}
                className={cn(
                  "flex min-h-11 w-full cursor-pointer items-start gap-3 rounded-sm border border-hairline bg-card p-3 text-left",
                  (m.key === selected || lit) && LIT_BOX,
                  lit && pulse,
                )}
              >
                <EvidencePin n={m.n} />
                <span className="flex min-w-0 flex-1 flex-col gap-1">
                  <span className="type-label-strong text-ink">{m.label}</span>
                  <MeasurementValue display={m.display} band={m.band} size="row" className="gap-1" />
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </Disclosure>
  );
}

const MARK = {
  pass: { glyph: <Check className="size-3" strokeWidth={3} />, className: "bg-confidence-high text-on-confidence" },
  warn: { glyph: "!", className: "text-confidence-medium" },
  fail: { glyph: "×", className: "text-confidence-low" },
} as const;

/** "Clip checks passed · n of n": every clip check with ✓ or the medium `!`, and the fps warning line. */
function ClipChecks({ clipChecks }: { clipChecks: EvidenceResult["clipChecks"] }) {
  if (clipChecks.total === 0) return null;
  return (
    <Disclosure
      slot="clip-checks"
      variant="outline"
      summary={() => (
        <>
          <span
            aria-hidden="true"
            className="inline-flex size-4 shrink-0 items-center justify-center rounded-full bg-confidence-high text-on-confidence"
          >
            <Check className="size-2.5" strokeWidth={3} />
          </span>
          {/* One name for assistive tech ("Clip checks passed · 5 of 5"); the visible parts are split. */}
          <span className="sr-only">{COPY.clipChecksName(clipChecks.passed, clipChecks.total)}</span>
          <span aria-hidden="true" className="flex-1 type-row-title text-ink">
            {COPY.clipChecks}
          </span>
          <span aria-hidden="true" data-slot="clip-checks-count" className="type-mono-meta text-ink-2">
            {COPY.clipCount(clipChecks.passed, clipChecks.total)}
          </span>
        </>
      )}
    >
      <ul className="flex flex-col gap-2 px-1">
        {clipChecks.items.map((check) => (
          <li key={check.key} data-slot="clip-check" data-outcome={check.outcome} className="flex items-center gap-2 type-body text-ink">
            <span
              aria-hidden="true"
              className={cn(
                "inline-flex size-4 shrink-0 items-center justify-center rounded-full type-label",
                MARK[check.outcome].className,
              )}
            >
              {MARK[check.outcome].glyph}
            </span>
            <span data-slot="clip-check-display">{check.display}</span>
          </li>
        ))}
      </ul>
      {clipChecks.warning ? (
        <InlineMessage variant="warning" role={null} className="mt-3">
          {clipChecks.warning}
        </InlineMessage>
      ) : null}
    </Disclosure>
  );
}

type ResultSectionProps = {
  result: EvidenceResult;
  selected: string | null;
  onSelect: (key: string) => void;
  onOpenFrame?: (key: string, opener: HTMLElement) => void;
};

/**
 * A finished result in the panel and drawer (Story 4.5; DESIGN.md Evidence panel): the lead key
 * frames, the dashed legend, the cited measurement card, "n more measurements", "Clip checks passed
 * · n of n", then any remaining key frames. The card shows the selected measurement, else the
 * default cited one.
 */
export function EvidenceResultSection({ result, selected, onSelect, onOpenFrame }: ResultSectionProps) {
  const cited = citedMeasurement(result, selected);
  // The list keeps every measurement but the default cited one, whatever is selected.
  const defaultCited = citedMeasurement(result, null);
  const others = result.measurements.filter((m) => m !== defaultCited);
  const { litPins } = useEvidence();
  return (
    <div data-slot="evidence-result" className="flex flex-col gap-6">
      <FrameGrid slot="evidence-frames" entries={result.frames} selected={selected} onSelect={onSelect} onOpenFrame={onOpenFrame} />
      <DashedLegend items={result.legend} />
      {cited ? <MeasurementCard measurement={cited} selected={cited.key === selected} lit={litPins.includes(cited.key)} /> : null}
      {others.length > 0 || result.clipChecks.total > 0 ? (
        <div className="flex flex-col gap-4">
          <MoreMeasurements others={others} selected={selected} onSelect={onSelect} />
          <ClipChecks clipChecks={result.clipChecks} />
        </div>
      ) : null}
      <FrameGrid
        slot="evidence-other-frames"
        entries={result.otherFrames}
        selected={selected}
        onSelect={onSelect}
        onOpenFrame={onOpenFrame}
      />
    </div>
  );
}

/**
 * The tray's measurement cards on a result: the cited one first, then the others in evidence order.
 * The order is stable (the default cited card leads); a selection lights its card, never reorders.
 */
export function trayMeasurements(result: EvidenceResult): EvidenceMeasurement[] {
  const first = citedMeasurement(result, null);
  return first ? [first, ...result.measurements.filter((m) => m !== first)] : [...result.measurements];
}
