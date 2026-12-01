import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

type InlineMessageProps = {
  /** `error` = small confidence-low ×; `warning` = medium-coloured `!` (DESIGN.md Inline message). */
  variant?: "error" | "warning";
  id?: string;
  className?: string;
  children: ReactNode;
};

/**
 * One line of ink text under the control that caused it, with a small mark. Never a banner,
 * never a red fill. Rendered only after a submit or a failure, so it announces itself (role=alert).
 */
export function InlineMessage({ variant = "error", id, className, children }: InlineMessageProps) {
  return (
    <p id={id} role="alert" data-slot="inline-message" data-variant={variant} className={cn("flex items-start gap-1.5 type-body text-ink", className)}>
      <span
        aria-hidden="true"
        data-slot="inline-message-mark"
        className={cn("shrink-0 type-label", variant === "error" ? "text-confidence-low" : "text-confidence-medium")}
      >
        {variant === "error" ? "×" : "!"}
      </span>
      <span>{children}</span>
    </p>
  );
}
