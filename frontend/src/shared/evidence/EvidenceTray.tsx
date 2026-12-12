"use client";

import { useRef } from "react";

import { cn } from "@/lib/utils";
import { LoadFailed, Sheet } from "@/shared/ui";

import { EVIDENCE_PANEL_COPY as COPY } from "./copy";
import { DiagramBlock, useScrollSelectedIntoView } from "./EvidenceContent";
import { EvidenceEntryBox } from "./EvidenceEntryBox";
import { trayMeasurements } from "./EvidenceResult";
import { useEvidence } from "./EvidenceProvider";
import { MeasurementCard } from "./MeasurementCard";
import type { EvidenceEntry, EvidenceModel } from "./model";

type TrayRowProps = {
  model: EvidenceModel;
  selected: string | null;
  onSelect: (key: string) => void;
  onOpenFrame: (key: string, opener: HTMLElement) => void;
};

/**
 * The entries in one horizontal row that scrolls inside itself; the selected one scrolls into view.
 * On a finished result (Story 4.5): the lead frames, a measurement card per measurement (cited
 * first, then evidence order), then the remaining frames.
 */
function TrayRow({ model, selected, onSelect, onOpenFrame }: TrayRowProps) {
  const { litPins } = useEvidence();
  const ref = useRef<HTMLDivElement>(null);
  useScrollSelectedIntoView(ref, selected);
  const box = (entry: EvidenceEntry) => (
    <EvidenceEntryBox
      key={entry.key}
      entry={entry}
      selected={entry.key === selected}
      onSelect={onSelect}
      onOpenFrame={onOpenFrame}
      className={cn("shrink-0", entry.layout === "measurement" ? "w-[220px]" : "w-[140px]")}
    />
  );
  const result = model.result;
  return (
    <div
      ref={ref}
      data-slot="evidence-tray-row"
      // The vertical padding keeps a cited frame's outline (3px outside) clear of the row's clip.
      className="-mx-6 flex items-start gap-3 overflow-x-auto overscroll-x-contain px-6 py-2"
    >
      {result ? (
        <>
          {result.frames.map(box)}
          {trayMeasurements(result).map((m) => (
            <MeasurementCard
              key={m.key}
              measurement={m}
              selected={m.key === selected}
              lit={litPins.includes(m.key)}
              size="card"
              className="w-[260px] shrink-0"
            />
          ))}
          {result.otherFrames.map(box)}
        </>
      ) : (
        model.entries.map(box)
      )}
    </div>
  );
}

/**
 * The Evidence tray below 768px (UX-DR13): the shared bottom sheet (handle, swipe down or scrim to
 * close) titled "Evidence · pinned live" in teal, with the entries in one horizontal row that
 * scrolls inside itself (the page never scrolls sideways). A key frame replaces the tray with its
 * sheet.
 */
export function EvidenceTray() {
  const { model, overlay, selected, select, openOverlay, closeOverlay, openFrame, overlayReturnFocus } = useEvidence();
  if (!model) return null;
  return (
    <Sheet
      open={overlay === "tray"}
      onOpenChange={(open) => (open ? openOverlay() : closeOverlay("tray"))}
      // Replaced by the key frame sheet: that sheet takes focus, so returning it here would steal it.
      // Opened by a pin or citation: focus returns to it (Story 4.6).
      finalFocus={overlay === "frame" ? false : overlayReturnFocus}
      // Opened at an item: focus the title, not the row's first entry, whose focus would scroll the
      // row back to the start and away from the item (Story 4.6).
      initialFocus={selected !== null ? "title" : undefined}
      title={COPY.trayTitle}
      titleClassName="text-evidence-teal"
      description={model.subtitle}
      className="md:hidden"
    >
      {model.failed ? <LoadFailed onRetry={model.failed.onRetry} /> : null}
      {model.diagram ? <DiagramBlock /> : null}
      <TrayRow model={model} selected={selected} onSelect={select} onOpenFrame={openFrame} />
    </Sheet>
  );
}
