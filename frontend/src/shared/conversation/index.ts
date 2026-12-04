// Shared conversation pieces (UX-DR8, UX-DR9, UX-DR49), used by the swing thread (3.5) and
// extended by 3.6, 3.8 and 3.9. Imports no slice and no src/app (ESLint boundaries).
export { CoachMessage } from "./CoachMessage";
export { CollapsedSystemLine } from "./CollapsedSystemLine";
export { CONVERSATION_COPY } from "./copy";
export { DisabledComposer } from "./DisabledComposer";
export { PlayerMessage, clipLength } from "./PlayerMessage";
export type { ClipEcho } from "./PlayerMessage";
export { PoliteAnnouncer } from "./PoliteAnnouncer";
export { TypingIndicator } from "./TypingIndicator";
