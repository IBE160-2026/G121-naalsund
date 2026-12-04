import { cn } from "@/lib/utils";

import { CONVERSATION_COPY as COPY } from "./copy";

/**
 * The composer before chat exists (UX-DR8, Epic 6 enables it): one line in a paper-2 pill, not an
 * input and not focusable, so nothing invites typing.
 */
export function DisabledComposer({ className }: { className?: string }) {
  return (
    <div
      data-slot="disabled-composer"
      aria-disabled="true"
      className={cn(
        "flex min-h-[52px] items-center rounded-full border border-hairline bg-paper-2 px-5 py-3 type-body text-ink-2",
        className,
      )}
    >
      {COPY.composerDisabled}
    </div>
  );
}
