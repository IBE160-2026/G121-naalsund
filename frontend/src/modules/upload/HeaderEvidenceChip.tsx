"use client";

import { EvidenceChip } from "@/shared/evidence";

/** The Evidence chip in the page header at 768–1343px (below 768px the top bar has it; from 1344px the panel shows). */
export function HeaderEvidenceChip() {
  return <EvidenceChip className="hidden md:max-[1344px]:inline-flex" />;
}
