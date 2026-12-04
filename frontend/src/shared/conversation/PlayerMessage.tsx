import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import { CONVERSATION_COPY as COPY } from "./copy";

/** The upload echo: what the player sent. Never fps (the server reports that, in a coach line). */
export type ClipEcho = {
  fileName: string;
  /** The clip length; null when the browser could not read it (the length is then left out). */
  durationMs: number | null;
  /**
   * First-frame thumbnail. Undefined: no thumbnail slot. Null: the browser could not decode the
   * clip, so the slot is an empty keyframe-ground box.
   */
  thumbnailUrl?: string | null;
  /** Sent fraction (0–1): draws the 4px clay bar along the bubble's bottom edge. */
  progress?: number;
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

function EchoThumbnail({ url }: { url: string | null }) {
  return (
    <span
      data-slot="clip-echo-thumbnail"
      aria-hidden="true"
      className="block size-[56px] shrink-0 overflow-hidden rounded-thumb bg-keyframe-ground"
    >
      {url ? (
        // A local data URL captured in the browser: next/image adds nothing here.
        // eslint-disable-next-line @next/next/no-img-element
        <img src={url} alt="" className="size-full object-cover" />
      ) : null}
    </span>
  );
}

function ProgressBar({ fraction }: { fraction: number }) {
  const percent = Math.round(Math.min(Math.max(fraction, 0), 1) * 100);
  return (
    <span
      role="progressbar"
      aria-label={COPY.sending}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={percent}
      data-slot="clip-echo-progress"
      className="absolute inset-x-0 bottom-0 block h-[4px]"
    >
      <span className="block h-full bg-clay transition-[width]" style={{ width: `${percent}%` }} />
    </span>
  );
}

/**
 * A player message (UX-DR9): right-aligned, the meta "You · HH:MM" above an ink bubble at most
 * 384px wide. The `echo` variant shows the clip's thumbnail (when given), file name and length in
 * mono, and while it uploads a 4px clay progress bar along the bubble's bottom edge.
 */
export function PlayerMessage({ time, echo, children, className }: PlayerMessageProps) {
  const hasProgress = echo?.progress !== undefined;
  return (
    <div data-slot="player-message" className={cn("flex min-w-0 flex-col items-end gap-2", className)}>
      <p data-slot="player-message-meta" className="type-meta text-ink-2">
        {COPY.you} · {time}
      </p>
      <div
        className={cn(
          "relative flex max-w-[384px] min-w-0 flex-col gap-1 overflow-hidden rounded-lg bg-ink px-4 py-3 text-ink-on-dark",
          hasProgress && "pb-4",
        )}
      >
        {echo ? (
          <div className="flex min-w-0 items-center gap-3">
            {echo.thumbnailUrl !== undefined ? <EchoThumbnail url={echo.thumbnailUrl} /> : null}
            <div className="flex min-w-0 flex-col gap-1">
              <span data-slot="clip-echo-name" className="type-player-message break-all">
                {echo.fileName}
              </span>
              {echo.durationMs !== null ? (
                <span data-slot="clip-echo-length" className="type-mono-meta text-ink-on-dark-2">
                  {clipLength(echo.durationMs)}
                </span>
              ) : null}
            </div>
          </div>
        ) : (
          <div className="type-player-message break-words">{children}</div>
        )}
        {echo && hasProgress ? <ProgressBar fraction={echo.progress ?? 0} /> : null}
      </div>
    </div>
  );
}
