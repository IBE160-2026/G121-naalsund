import type { ReactNode } from "react";

import { cn } from "@/lib/utils";
import { CoachMark } from "@/shared/layout";

import { CONVERSATION_COPY as COPY } from "./copy";

type CoachMessageProps = {
  /** Local "HH:MM", already formatted by the caller. */
  time: string;
  /** The message body (Newsreader, no bubble). */
  children: ReactNode;
  className?: string;
};

/**
 * A coach message (UX-DR8): the coach mark, an italic "Coach" in clay and the time, then the body
 * in Newsreader with no bubble. It arrives whole; announcing it is the caller's job (one polite
 * region per page), so the message itself is never a live region.
 */
export function CoachMessage({ time, children, className }: CoachMessageProps) {
  return (
    <div data-slot="coach-message" className={cn("flex min-w-0 flex-col gap-2", className)}>
      <div className="flex items-center gap-2">
        <CoachMark size={28} />
        <span className="type-coach-name text-clay">{COPY.coach}</span>
        <span data-slot="coach-message-time" className="type-meta text-ink-2">
          {time}
        </span>
      </div>
      <div data-slot="coach-message-body" className="type-coach-body break-words text-ink">
        {children}
      </div>
    </div>
  );
}
