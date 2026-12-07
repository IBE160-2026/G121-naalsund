import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import { CONVERSATION_COPY as COPY } from "./copy";

type DisabledComposerProps = {
  /** The line; default "You can ask the coach once the result is ready." */
  text?: ReactNode;
  id?: string;
  /** Programmatically focusable (`tabIndex=-1`): a jump target such as "Ask the coach" can land on it. */
  focusable?: boolean;
  className?: string;
};

/**
 * The composer while the coach cannot be asked (UX-DR8): before the result exists, or when the
 * model is down (Story 6.5 passes its own line). One line in a paper-2 pill, not an input and not
 * focusable, so nothing invites typing.
 */
export function DisabledComposer({ text = COPY.composerDisabled, id, focusable = false, className }: DisabledComposerProps) {
  return (
    <div
      id={id}
      tabIndex={focusable ? -1 : undefined}
      data-slot="disabled-composer"
      aria-disabled="true"
      className={cn(
        "flex min-h-[52px] items-center rounded-full border border-hairline bg-paper-2 px-5 py-3 type-body text-ink-2",
        className,
      )}
    >
      {text}
    </div>
  );
}
