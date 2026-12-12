// Copy owned by the shared conversation pieces (UX-DR8, UX-DR9). Slice copy stays in each slice.
export const CONVERSATION_COPY = {
  coach: "Coach",
  you: "You",
  typing: "Coach is watching your swing…",
  /** The disabled composer line before the result exists (Story 4.10, Story 6.5). */
  composerDisabled: "You can ask the coach once the result is ready.",
  /** The accessible name of the upload progress bar in the clip echo. */
  sending: "Sending clip",
  /** The collapsed system line's toggle (DESIGN.md Collapsed system line). */
  show: "Show",
  hide: "Hide",
} as const;
