"use client";

import { cn } from "@/lib/utils";

import { EVIDENCE_PANEL_COPY as COPY } from "./copy";
import { EvidencePin } from "./EvidencePin";
import { useEvidence } from "./EvidenceProvider";
import { pinName } from "./model";
import { useEvidenceViewport } from "./useMedia";

/** The peek bar's height; `EvidencePeekSpacer` reserves the same at the end of the thread. */
const PEEK_HEIGHT = "h-[84px]";

/**
 * The tray peeking at the bottom of a phone while the analysis runs (UX-DR13): the handle (a button
 * "Open evidence"), the "Evidence · pinned live" title and the pins in a row. A pin opens the tray at
 * its entry. Hidden while the tray is open.
 */
export function EvidencePeek() {
  const { model, overlay, cite, openOverlay } = useEvidence();
  if (!model) return null;
  const pins = model.entries.flatMap((e) => (e.kind === "pin" ? [e] : []));
  return (
    <div
      data-slot="evidence-peek"
      className={cn(
        "fixed inset-x-0 bottom-0 flex flex-col overflow-hidden rounded-t-lg border-t border-hairline bg-card md:hidden",
        PEEK_HEIGHT,
        overlay === "tray" && "invisible",
      )}
    >
      <button
        type="button"
        aria-label={COPY.open}
        aria-haspopup="dialog"
        onClick={openOverlay}
        className="flex h-7 w-full shrink-0 cursor-pointer items-center justify-center"
      >
        <span
          aria-hidden="true"
          className="h-[5px] w-10 rounded-full bg-hairline"
        />
      </button>
      <div className="flex min-w-0 items-center gap-3 px-gutter-mobile pb-2">
        <p className="shrink-0 type-label-strong text-evidence-teal">
          {COPY.trayTitle}
        </p>
        <div
          data-slot="evidence-peek-pins"
          className="flex min-h-11 min-w-0 flex-1 items-center gap-1 overflow-x-auto"
        >
          {pins.length === 0 ? (
            <p className="truncate type-meta text-ink-2">{model.subtitle}</p>
          ) : (
            pins.map((pin) => (
              <button
                key={pin.key}
                type="button"
                aria-label={pinName(pin.n, pin.label)}
                aria-haspopup="dialog"
                // Cite: the tray opens at the pin, and focus returns here when it closes.
                onClick={(event) => cite(pin.key, event.currentTarget)}
                className="inline-flex size-11 shrink-0 cursor-pointer items-center justify-center rounded-full"
              >
                <EvidencePin n={pin.n} />
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
}

/** Reserves the peek bar's height at the end of the thread on a phone while it peeks. */
export function EvidencePeekSpacer() {
  const { model } = useEvidence();
  const viewport = useEvidenceViewport();
  if (!model?.peek || viewport !== "phone") return null;
  return (
    <div
      data-slot="evidence-peek-spacer"
      aria-hidden="true"
      className={cn("shrink-0 md:hidden", PEEK_HEIGHT)}
    />
  );
}
