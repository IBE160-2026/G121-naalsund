"use client";

import { Pin as PinIcon } from "lucide-react";
import { type ReactNode, type RefObject, useEffect, useRef } from "react";

import { cn } from "@/lib/utils";
import { LoadFailed, PlacementDiagram } from "@/shared/ui";

import { EVIDENCE_PANEL_COPY as COPY } from "./copy";
import { EvidenceEntryBox } from "./EvidenceEntryBox";
import { EvidenceResultSection } from "./EvidenceResult";
import { useEvidence } from "./EvidenceProvider";
import { type EvidenceModel, evidenceCount } from "./model";
import { REDUCED_MOTION_QUERY, useMedia } from "./useMedia";

export const EVIDENCE_TITLE = "type-panel-title text-ink";

/**
 * Scroll the selected entry inside `ref` into view: on mount, whenever the selection changes, and
 * on every cite (Story 4.6), also when the same key is cited again. The first scroll after the view
 * mounts is instant (a drawer or tray opens *at* the item, it does not glide there); later scrolls
 * are smooth, or instant under
 * `prefers-reduced-motion: reduce`. A reduced-motion change alone never scrolls.
 */
export function useScrollSelectedIntoView(ref: RefObject<HTMLElement | null>, selected: string | null) {
  const { citeCount } = useEvidence();
  const reduced = useMedia(REDUCED_MOTION_QUERY);
  const reducedRef = useRef(reduced);
  const mounted = useRef(false);
  useEffect(() => {
    reducedRef.current = reduced;
  }, [reduced]);
  useEffect(() => {
    const opening = !mounted.current;
    const behavior: ScrollBehavior = opening || reducedRef.current ? "auto" : "smooth";
    // After the next frame: a drawer or tray that just opened is still being placed by its portal,
    // and a scroll made before that is lost. (Marked mounted there, so a cancelled first run still
    // counts as opening.)
    const frame = requestAnimationFrame(() => {
      mounted.current = true;
      if (selected === null) return;
      const el = ref.current?.querySelector<HTMLElement>("[aria-current='true']");
      el?.scrollIntoView?.({ block: "nearest", inline: "nearest", behavior });
    });
    return () => cancelAnimationFrame(frame);
  }, [ref, selected, citeCount]);
}

/** "Where to put the phone" with the placement diagram (before upload). */
export function DiagramBlock() {
  return (
    <section data-slot="evidence-diagram" className="flex flex-col gap-3">
      <h3 className="type-label-strong text-ink">{COPY.diagramTitle}</h3>
      <div className="rounded-frame border border-hairline bg-paper p-3">
        <PlacementDiagram />
      </div>
    </section>
  );
}

type EvidenceContentProps = {
  model: EvidenceModel;
  /** The title element ("Evidence"): an `<h2>` in the panel, the dialog title in the drawer. */
  title: ReactNode;
  selected: string | null;
  onSelect: (key: string) => void;
  /** Open a key frame's sheet. */
  onOpenFrame?: (key: string, opener: HTMLElement) => void;
  /** Scroll the selected entry into view (the panel and the drawer, Story 4.6). */
  scrollSelected?: boolean;
  headerClassName?: string;
};

/**
 * The panel content shared by the ≥1344px column and the drawer (UX-DR10–UX-DR12): the teal pin,
 * "Evidence", the count in mono teal ("n pins" on a result), the subtitle; the shared load-failure
 * line when the page failed to load; the placement diagram before upload; then a finished result's
 * section (Story 4.5), or the entries in model order, frames two per row and measurements full width.
 */
export function EvidenceContent({
  model,
  title,
  selected,
  onSelect,
  onOpenFrame,
  scrollSelected = false,
  headerClassName,
}: EvidenceContentProps) {
  const ref = useRef<HTMLDivElement>(null);
  useScrollSelectedIntoView(ref, scrollSelected ? selected : null);
  return (
    <div ref={ref} data-slot="evidence-content" className="flex flex-col gap-6">
      <div data-slot="evidence-header" className={cn("flex flex-col gap-1", headerClassName)}>
        <div className="flex items-center gap-2">
          <PinIcon aria-hidden="true" className="size-4 shrink-0 text-evidence-teal" />
          {title}
          <span data-slot="evidence-count" aria-hidden="true" className="ml-auto type-mono-meta text-evidence-teal">
            {model.result ? COPY.pins(evidenceCount(model)) : evidenceCount(model)}
          </span>
        </div>
        <p data-slot="evidence-subtitle" className="type-meta text-ink-2">
          {model.subtitle}
        </p>
      </div>
      {model.failed ? <LoadFailed onRetry={model.failed.onRetry} /> : null}
      {model.diagram ? <DiagramBlock /> : null}
      {model.result ? (
        <EvidenceResultSection result={model.result} selected={selected} onSelect={onSelect} onOpenFrame={onOpenFrame} />
      ) : (
        <div data-slot="evidence-entries" className="grid grid-cols-2 items-start gap-4">
          {model.entries.map((entry) => (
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
      )}
    </div>
  );
}
