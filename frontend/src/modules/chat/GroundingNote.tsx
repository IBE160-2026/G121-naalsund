import { Lock } from "lucide-react";

import { CHAT_COPY as COPY } from "./copy";

/**
 * The grounding note under every composer state (DESIGN.md): a lock and one meta line, the long
 * form from 768px up and the short form below. Always visible; no close control.
 */
export function GroundingNote() {
  return (
    <p data-slot="grounding-note" className="flex items-center gap-2 px-1 type-meta text-ink-2">
      <Lock aria-hidden="true" focusable="false" className="size-3.5 shrink-0" />
      <span className="max-md:hidden">{COPY.grounding}</span>
      <span className="md:hidden">{COPY.groundingShort}</span>
    </p>
  );
}
