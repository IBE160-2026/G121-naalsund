"use client";

import { cn } from "@/lib/utils";

import { EVIDENCE_PANEL_COPY as COPY } from "./copy";
import { useEvidence } from "./EvidenceProvider";
import { evidenceCount } from "./model";

/**
 * The Evidence chip (UX-DR13): "Evidence · n" (n = evidence items), a 30px pill in a 44px hit
 * area. Idle (paper-2) at 0 pins, teal tint from the first pin. It opens the drawer (768–1343px) or the tray (<768px).
 * Nothing while no page has registered an Evidence model.
 */
export function EvidenceChip({ className }: { className?: string }) {
  const { model, overlay, openOverlay } = useEvidence();
  if (!model) return null;
  const n = evidenceCount(model);
  return (
    <button
      type="button"
      data-slot="evidence-chip"
      data-active={n > 0}
      aria-haspopup="dialog"
      aria-expanded={overlay === "drawer" || overlay === "tray"}
      onClick={openOverlay}
      className={cn("inline-flex min-h-11 shrink-0 cursor-pointer items-center rounded-full", className)}
    >
      <span
        className={cn(
          "inline-flex h-[30px] items-center rounded-full px-3 type-chip whitespace-nowrap",
          n > 0 ? "bg-evidence-tint text-evidence-teal" : "bg-paper-2 text-evidence-idle",
        )}
      >
        {COPY.chip(n)}
      </span>
    </button>
  );
}
