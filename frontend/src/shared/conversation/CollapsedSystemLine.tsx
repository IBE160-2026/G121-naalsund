"use client";

import { type ReactNode, useId, useState } from "react";

import { cn } from "@/lib/utils";

import { CONVERSATION_COPY as COPY } from "./copy";

type CollapsedSystemLineProps = {
  /** The one-line summary, already built by the caller (e.g. "Clip received · … · analysed in 41 s"). */
  summary: string;
  /** What the line folds away; Show expands it in place under the pill. */
  children: ReactNode;
  className?: string;
};

/**
 * A collapsed system line (DESIGN.md "Collapsed system line"): a 40px paper-2 pill with a check
 * circle, the summary in meta type and a Show/Hide button (44px hit area, `aria-expanded`). The
 * folded messages render in place under the pill while expanded, and not at all while folded.
 */
export function CollapsedSystemLine({ summary, children, className }: CollapsedSystemLineProps) {
  const [expanded, setExpanded] = useState(false);
  const regionId = useId();
  return (
    <div data-slot="collapsed-system-line" className={cn("flex min-w-0 flex-col gap-6", className)}>
      <div
        data-slot="collapsed-system-line-pill"
        className="flex h-[40px] min-w-0 items-center gap-2 rounded-full bg-paper-2 pr-1 pl-3"
      >
        <svg viewBox="0 0 16 16" width={16} height={16} aria-hidden="true" focusable="false" className="shrink-0">
          <circle cx="8" cy="8" r="8" className="fill-confidence-high" />
          <path
            d="M4.6 8.2 L7 10.6 L11.4 5.6"
            className="fill-none stroke-on-confidence"
            strokeWidth={1.6}
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
        <span data-slot="collapsed-system-line-summary" title={summary} className="min-w-0 flex-1 truncate type-meta text-ink-2">
          {summary}
        </span>
        <button
          type="button"
          aria-expanded={expanded}
          aria-controls={expanded ? regionId : undefined}
          onClick={() => setExpanded((open) => !open)}
          className="inline-flex h-11 min-w-11 shrink-0 cursor-pointer items-center justify-center gap-1 rounded-full px-3 type-meta text-ink"
        >
          {expanded ? COPY.hide : COPY.show}
          <span aria-hidden="true">{expanded ? "▴" : "▾"}</span>
        </button>
      </div>
      {expanded ? (
        <div id={regionId} data-slot="collapsed-system-line-content" className="flex min-w-0 flex-col gap-6">
          {children}
        </div>
      ) : null}
    </div>
  );
}
