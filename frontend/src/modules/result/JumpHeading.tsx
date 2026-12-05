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

/** What a section scrolls into view by: its `<section>`, else the heading itself (the no-fault title). */
const sectionOf = (heading: HTMLElement) => heading.closest<HTMLElement>("section") ?? heading;

/**
 * Scroll the jump target `id` into view (its section's top, smooth unless the player asked for less
 * motion) and focus its heading without a second scroll. Shared by the jump chips (Story 4.10) and
 * the phone "Next: what to practise" row (Story 4.11). False when the heading is not in the page.
 */
export function jumpTo(id: string, reduced: boolean): boolean {
  const heading = document.getElementById(id);
  if (!heading) return false;
  sectionOf(heading).scrollIntoView({ block: "start", behavior: reduced ? "auto" : "smooth" });
  heading.focus({ preventScroll: true });
  return true;
}
