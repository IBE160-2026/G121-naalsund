"use client";

import { ChevronRight } from "lucide-react";
import { type ReactNode, useId, useState } from "react";

import { cn } from "@/lib/utils";

const ROW = {
  /** "n more measurements": paper 2, rounded sm, 66px. */
  filled: "min-h-[66px] bg-paper-2",
  /** "Clip checks passed · n of n": hairline outline, 46px. */
  outline: "min-h-[46px] border border-hairline",
  /** "Read my full explanation · n words" (Story 4.7): no fill, no border; row-title + meta count, 44px. */
  text: "min-h-11 px-0",
} as const;

type DisclosureProps = {
  /** Which disclosure (a data-slot for tests and styling hooks). */
  slot: string;
  variant: keyof typeof ROW;
  /** The row's content (title, collapsed line, count); receives whether it is open. */
  summary: (open: boolean) => ReactNode;
  /** What opens in place under the row. */
  children: ReactNode;
  className?: string;
};

/**
 * A disclosure row (DESIGN.md Disclosure rows): a full-width button (at least 44px) with a chevron
 * that opens its content in place under it. Open state is component state only: it is never
 * persisted, so reopening the page shows the row collapsed.
 */
export function Disclosure({ slot, variant, summary, children, className }: DisclosureProps) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  return (
    <div data-slot={slot} data-open={open} className={cn("flex flex-col gap-3", className)}>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((o) => !o)}
        className={cn(
          "flex w-full cursor-pointer items-center gap-3 rounded-sm px-4 py-3 text-left",
          ROW[variant],
        )}
      >
        <span className="flex min-w-0 flex-1 items-center gap-3">{summary(open)}</span>
        <ChevronRight
          aria-hidden="true"
          className={cn("size-4 shrink-0 text-ink-2 motion-safe:transition-transform", open && "rotate-90")}
        />
      </button>
      <div id={panelId} data-slot={`${slot}-content`} hidden={!open}>
        {open ? children : null}
      </div>
    </div>
  );
}
