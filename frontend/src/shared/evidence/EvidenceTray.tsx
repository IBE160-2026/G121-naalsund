"use client";

import { useRef } from "react";

import { cn } from "@/lib/utils";
import { Sheet } from "@/shared/ui";

import { EVIDENCE_PANEL_COPY as COPY } from "./copy";
import { DiagramBlock, useScrollSelectedIntoView } from "./EvidenceContent";
import { EvidenceEntryBox } from "./EvidenceEntryBox";
import { useEvidence } from "./EvidenceProvider";
import type { EvidenceModel } from "./model";

type TrayRowProps = {
  model: EvidenceModel;
  selected: string | null;
  onSelect: (key: string) => void;
  onOpenFrame: (key: string, opener: HTMLElement) => void;
};

/** The entries in one horizontal row that scrolls inside itself; the selected one scrolls into view. */
function TrayRow({ model, selected, onSelect, onOpenFrame }: TrayRowProps) {
  const ref = useRef<HTMLDivElement>(null);
  useScrollSelectedIntoView(ref, selected);
  return (
    <div
      ref={ref}
      data-slot="evidence-tray-row"
      // The vertical padding keeps a cited frame's outline (3px outside) clear of the row's clip.
      className="-mx-6 flex items-start gap-3 overflow-x-auto overscroll-x-contain px-6 py-2"
    >
      {model.entries.map((entry) => (
        <EvidenceEntryBox
          key={entry.key}
          entry={entry}
          selected={entry.key === selected}
          onSelect={onSelect}
          onOpenFrame={onOpenFrame}
          className={cn("shrink-0", entry.layout === "measurement" ? "w-[220px]" : "w-[140px]")}
        />
      ))}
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
  const { model, overlay, selected, select, openOverlay, closeOverlay, openFrame } = useEvidence();
  if (!model) return null;
  return (
    <Sheet
      open={overlay === "tray"}
      onOpenChange={(open) => (open ? openOverlay() : closeOverlay("tray"))}
      // Replaced by the key frame sheet: that sheet takes focus, so returning it here would steal it.
      finalFocus={overlay !== "frame"}
      title={COPY.trayTitle}
      titleClassName="text-evidence-teal"
      description={model.subtitle}
      className="md:hidden"
    >
      {model.diagram ? <DiagramBlock /> : null}
      <TrayRow model={model} selected={selected} onSelect={select} onOpenFrame={openFrame} />
    </Sheet>
  );
}
