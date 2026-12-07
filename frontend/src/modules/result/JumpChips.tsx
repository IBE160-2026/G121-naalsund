"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { cn } from "@/lib/utils";
import type { AnalysisResult } from "@/shared/api";
import { REDUCED_MOTION_QUERY, useMedia } from "@/shared/evidence";

import { RESULT_COPY as COPY } from "./copy";
import { focusComposer } from "./askCoach";
import { jumpTo } from "./JumpHeading";
import { jumpTargetsOf } from "./select";
import { usePhoneLayout } from "./usePhoneLayout";

/**
 * How far below the bar's bottom edge a heading may sit and still count as reached (px): covers a
 * section that landed at its 64px scroll margin and the "Also checked" title inside its card (~81px).
 */
const SLACK = 32;
/** How long a chip activation keeps its chip active while the smooth scroll runs (ms). */
const LOCK_MS = 1000;

/** The 34px pill with a 44px hit area: the pseudo-element reaches 5px above and below it. */
const CHIP =
  "relative h-[34px] shrink-0 rounded-full px-3.5 type-chip whitespace-nowrap after:absolute after:inset-x-0 after:-inset-y-[5px] after:content-['']";

/**
 * The index of the target that is in view: the last one whose heading top is at or above `edge`;
 * before the first one, the first; at the end of the page, the last.
 */
function activeIndexFor(ids: readonly string[], edge: number): number {
  const doc = document.documentElement;
  if (window.scrollY > 0 && window.innerHeight + window.scrollY >= doc.scrollHeight - 2) return ids.length - 1;
  let active = 0;
  ids.forEach((id, i) => {
    const heading = document.getElementById(id);
    if (heading && heading.getBoundingClientRect().top <= edge) active = i;
  });
  return active;
}

/**
 * The "Jump to" chip bar under the result header (Story 4.10): one chip per result section in
 * reading order (per fault when several; below 768px the phone reading order, Story 4.11). A chip
 * scrolls to its section and focuses its heading; the ink chip follows the window scroll. Sticky at
 * the top so it stays in reach on a long result. While chat is on (`askCoachTarget`, Story 6.5) a
 * last "Ask the coach" chip focuses the composer; it is never the scroll-tracked active chip.
 */
export function JumpChips({ result, askCoachTarget }: { result: AnalysisResult; askCoachTarget?: string }) {
  const phone = usePhoneLayout();
  const targets = useMemo(() => jumpTargetsOf(result, phone ? "phone" : "desktop"), [result, phone]);
  const ids = useMemo(() => targets.map((t) => t.id), [targets]);
  const reduced = useMedia(REDUCED_MOTION_QUERY);
  const barRef = useRef<HTMLElement>(null);
  const rowRef = useRef<HTMLDivElement>(null);
  const lockUntil = useRef(0);
  const [activeId, setActiveId] = useState<string | null>(null);
  const active = activeId !== null && ids.includes(activeId) ? activeId : (ids[0] ?? null);

  useEffect(() => {
    let frame = 0;
    const update = () => {
      frame = 0;
      if (Date.now() < lockUntil.current) return;
      const bar = barRef.current;
      const edge = (bar ? bar.getBoundingClientRect().bottom : 0) + SLACK;
      setActiveId(ids[activeIndexFor(ids, edge)] ?? null);
    };
    const schedule = () => {
      if (frame === 0) frame = window.requestAnimationFrame(update);
    };
    // The jump's scroll ended: unlock and catch up on the scrolls skipped during the lock.
    const release = () => {
      lockUntil.current = 0;
      schedule();
    };
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    window.addEventListener("scrollend", release);
    // A page restored mid-scroll: compute the active chip once on mount.
    schedule();
    return () => {
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
      window.removeEventListener("scrollend", release);
      if (frame !== 0) window.cancelAnimationFrame(frame);
    };
  }, [ids]);

  // Keep the active chip visible in a row that scrolls sideways (phone widths), also when the chips
  // reorder because the layout crossed 768px (`ids`).
  useEffect(() => {
    const row = rowRef.current;
    const chip = row?.querySelector<HTMLElement>("[aria-current='true']");
    if (!row || !chip) return;
    if (chip.offsetLeft < row.scrollLeft) row.scrollLeft = chip.offsetLeft;
    else if (chip.offsetLeft + chip.offsetWidth > row.scrollLeft + row.clientWidth) {
      row.scrollLeft = chip.offsetLeft + chip.offsetWidth - row.clientWidth;
    }
  }, [active, ids]);

  const jump = useCallback(
    (id: string) => {
      setActiveId(id);
      // The smooth scroll that follows reports its first position a frame later, after the lock is set.
      if (jumpTo(id, reduced)) lockUntil.current = Date.now() + LOCK_MS;
    },
    [reduced],
  );

  if (targets.length === 0) return null;
  return (
    <nav
      ref={barRef}
      data-slot="jump-chips"
      aria-label={COPY.jumpTo}
      className="sticky top-0 z-10 flex min-w-0 items-center gap-3 border-b border-hairline bg-paper py-1"
    >
      <p className="shrink-0 type-meta text-ink-2">{COPY.jumpTo}</p>
      <div ref={rowRef} className="relative flex min-w-0 flex-1 items-center gap-2 overflow-x-auto px-1 py-[5px]">
        {targets.map((target) => {
          const current = target.id === active;
          return (
            <button
              key={target.id}
              type="button"
              data-slot={current ? "jump-chip-active" : "jump-chip"}
              data-target={target.id}
              aria-current={current ? "true" : undefined}
              onClick={() => jump(target.id)}
              className={cn(CHIP, current ? "bg-ink text-ink-on-dark" : "border border-hairline bg-card text-ink")}
            >
              {target.label}
            </button>
          );
        })}
        {askCoachTarget !== undefined ? (
          <button
            type="button"
            data-slot="jump-chip-ask"
            data-target={askCoachTarget}
            onClick={() => focusComposer(askCoachTarget, reduced)}
            className={cn(CHIP, "border border-hairline bg-card text-ink")}
          >
            {COPY.jump.askCoach}
          </button>
        ) : null}
      </div>
    </nav>
  );
}
