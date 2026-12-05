import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

const VARIANT = {
  /** Card fill with a hairline border so the medium colour keeps its contrast (DESIGN.md, UX-DR3). */
  possible: "bg-card border border-hairline text-confidence-medium",
  "not-found": "bg-paper-2 text-ink-2",
} as const;

type StatusChipProps = {
  variant: keyof typeof VARIANT;
  /** The chip's words ("possible" / "not found"), from the caller's copy. */
  children: ReactNode;
  className?: string;
};

/** A small text-only status chip (DESIGN.md Status chip): a fault's outcome in the "Also checked" card. */
export function StatusChip({ variant, children, className }: StatusChipProps) {
  return (
    <span
      data-slot="status-chip"
      data-variant={variant}
      className={cn(
        "inline-flex h-6 shrink-0 items-center rounded-full px-2.5 whitespace-nowrap type-label-sm",
        VARIANT[variant],
        className,
      )}
    >
      {children}
    </span>
  );
}
