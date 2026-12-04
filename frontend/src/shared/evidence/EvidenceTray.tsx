"use client";

import { useRef } from "react";

import { cn } from "@/lib/utils";
import { Sheet } from "@/shared/ui";

import { EVIDENCE_PANEL_COPY as COPY } from "./copy";
import { DiagramBlock, useScrollSelectedIntoView } from "./EvidenceContent";
import { EvidenceEntryBox } from "./EvidenceEntryBox";
import { useEvidence } from "./EvidenceProvider";
import type { EvidenceModel } from "./model";

type TrayRowProps = { model: EvidenceModel; selected: string | null; onSelect: (key: string) => void };

/** The entries in one horizontal row that scrolls inside itself; the selected one scrolls into view. */
function TrayRow({ model, selected, onSelect }: TrayRowProps) {
  const ref = useRef<HTMLDivElement>(null);
  useScrollSelectedIntoView(ref, selected);
  return (
    <div
      ref={ref}
      data-slot="evidence-tray-row"
      className="-mx-6 flex gap-3 overflow-x-auto overscroll-x-contain px-6 pb-1"
    >
      {model.entries.map((entry) => (
        <EvidenceEntryBox
          key={entry.key}
          entry={entry}
          selected={entry.key === selected}
          onSelect={onSelect}
          className={cn("shrink-0", entry.layout === "measurement" ? "w-[220px]" : "w-[140px]")}
        />
      ))}
    </div>
  );
}

/**
 * The Evidence tray below 768px (UX-DR13): the shared bottom sheet (handle, swipe down or scrim to
 * close) titled "Evidence · pinned live" in teal, with the entries in one horizontal row that
 * scrolls inside itself (the page never scrolls sideways).
 */
export function EvidenceTray() {
  const { model, overlay, selected, select, openOverlay, closeOverlay } = useEvidence();
  if (!model) return null;
  return (
    <Sheet
      open={overlay === "tray"}
      onOpenChange={(open) => (open ? openOverlay() : closeOverlay())}
      title={COPY.trayTitle}
      titleClassName="text-evidence-teal"
      description={model.subtitle}
      className="md:hidden"
    >
      {model.diagram ? <DiagramBlock /> : null}
      <TrayRow model={model} selected={selected} onSelect={select} />
    </Sheet>
  );
}
