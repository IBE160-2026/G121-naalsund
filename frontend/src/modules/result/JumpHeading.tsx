import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * A jump target's focus heading (Story 4.10): focusable by script only, no focus outline (the
 * section scrolls into view instead), and a scroll margin taller than the sticky "Jump to" bar.
 * Sections the chips scroll to carry the same margin.
 */
export const JUMP_SCROLL_MARGIN = "scroll-mt-16";
export const JUMP_HEADING = cn("outline-none", JUMP_SCROLL_MARGIN);

/** The visually hidden `<h2>` that opens a Verdict, Why or Practise section. */
export function JumpHeading({ id, children }: { id: string; children: ReactNode }) {
  return (
    <h2 id={id} tabIndex={-1} className={cn("sr-only", JUMP_HEADING)}>
      {children}
    </h2>
  );
}
