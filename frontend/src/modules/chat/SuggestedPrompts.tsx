"use client";

import { cn } from "@/lib/utils";
import { MD_QUERY, useMedia } from "@/shared/evidence";

import { CHAT_COPY as COPY } from "./copy";

type SuggestedPromptsProps = {
  /** The server's prompts (from `rules.yaml`, minus the ones already asked), in order. */
  prompts: readonly string[];
  /** Send this prompt as the player's message (the composer's path). */
  onPick: (prompt: string) => void;
};

/**
 * The suggested prompts above the composer (Story 6.6): from 768px up to three card pills that wrap,
 * below 768px only the first, full width (44px hit area). Nothing for an empty list.
 */
export function SuggestedPrompts({ prompts, onPick }: SuggestedPromptsProps) {
  const md = useMedia(MD_QUERY);
  const shown = prompts.slice(0, md ? 3 : 1);
  if (shown.length === 0) return null;
  return (
    <ul data-slot="suggested-prompts" aria-label={COPY.promptsLabel} className="flex min-w-0 flex-wrap gap-2">
      {shown.map((prompt) => (
        <li key={prompt} className={cn("min-w-0", !md && "w-full")}>
          <button
            type="button"
            data-slot="suggested-prompt"
            onClick={() => onPick(prompt)}
            className={cn(
              "inline-flex min-h-[34px] max-w-full cursor-pointer items-center rounded-full border border-hairline bg-card px-4 py-1.5 text-left type-chip text-ink",
              !md && "min-h-11 w-full",
            )}
          >
            {prompt}
          </button>
        </li>
      ))}
    </ul>
  );
}
