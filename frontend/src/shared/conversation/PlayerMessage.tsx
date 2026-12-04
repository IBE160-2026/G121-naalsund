import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import { CONVERSATION_COPY as COPY } from "./copy";

/** The upload echo: what the player sent. Never fps (the server reports that, in a coach line). */
export type ClipEcho = {
  fileName: string;
  durationMs: number;
};

type PlayerMessageProps = {
  /** Local "HH:MM", already formatted by the caller. */
  time: string;
  /** Renders the clip echo (file name + length in mono) instead of `children`. */
  echo?: ClipEcho;
  children?: ReactNode;
  className?: string;
};

/** "3.8 s": milliseconds as seconds with one decimal. */
export function clipLength(durationMs: number): string {
  return `${(durationMs / 1000).toFixed(1)} s`;
}

/**
 * A player message (UX-DR9): right-aligned, the meta "You · HH:MM" above an ink bubble at most
 * 384px wide. The `echo` variant shows the clip's file name and its length in mono.
 */
export function PlayerMessage({ time, echo, children, className }: PlayerMessageProps) {
  return (
    <div data-slot="player-message" className={cn("flex min-w-0 flex-col items-end gap-2", className)}>
      <p data-slot="player-message-meta" className="type-meta text-ink-2">
        {COPY.you} · {time}
      </p>
      <div className="flex max-w-[384px] min-w-0 flex-col gap-1 rounded-lg bg-ink px-4 py-3 text-ink-on-dark">
        {echo ? (
          <>
            <span data-slot="clip-echo-name" className="type-player-message break-all">
              {echo.fileName}
            </span>
            <span data-slot="clip-echo-length" className="type-mono-meta text-ink-on-dark-2">
              {clipLength(echo.durationMs)}
            </span>
          </>
        ) : (
          <div className="type-player-message break-words">{children}</div>
        )}
      </div>
    </div>
  );
}
