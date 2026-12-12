import { cn } from "@/lib/utils";
import { CoachMark } from "@/shared/layout";

import { CONVERSATION_COPY as COPY } from "./copy";

type TypingIndicatorProps = {
  /** The italic line next to the dots; `null` shows the mark and the dots only (the chat, Story 6.5). */
  label?: string | null;
  className?: string;
};

/**
 * "Coach is watching your swing…" (UX-DR8): the coach mark, three static ink-2 dots in a small
 * card pill (hidden from assistive tech) and an italic line. Static, and not a live region.
 */
export function TypingIndicator({ label = COPY.typing, className }: TypingIndicatorProps) {
  return (
    <div data-slot="typing-indicator" className={cn("flex items-center gap-2", className)}>
      <CoachMark size={28} />
      <span
        aria-hidden="true"
        data-slot="typing-dots"
        className="flex h-[32px] shrink-0 items-center gap-[3px] rounded-full border border-hairline bg-card px-3"
      >
        <span className="size-1.5 rounded-full bg-ink-2" />
        <span className="size-1.5 rounded-full bg-ink-2 opacity-60" />
        <span className="size-1.5 rounded-full bg-ink-2 opacity-30" />
      </span>
      {label !== null ? <span className="type-coach-body text-ink-2 italic">{label}</span> : null}
    </div>
  );
}
