import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

type InlineMessageProps = {
  /** `error` = small confidence-low ×; `warning` = medium-coloured `!` (DESIGN.md Inline message). */
  variant?: "error" | "warning";
  id?: string;
  /**
   * Default `alert`: a message rendered after a submit or a failure. Pass `null` (no role) or
   * `note` for a line that appears mid-poll and is announced politely by the page instead (UX-DR49).
   */
  role?: "alert" | "note" | null;
  className?: string;
  children: ReactNode;
};

/**
 * One line of ink text under the control that caused it, with a small mark. Never a banner,
 * never a red fill. By default rendered only after a submit or a failure, so it announces itself
 * (role=alert); a polite caller passes another `role`.
 */
export function InlineMessage({ variant = "error", id, role = "alert", className, children }: InlineMessageProps) {
  return (
    <p id={id} role={role ?? undefined} data-slot="inline-message" data-variant={variant} className={cn("flex items-start gap-1.5 type-body text-ink", className)}>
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
