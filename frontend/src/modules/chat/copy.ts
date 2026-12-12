// UI copy of the chat slice (Story 6.5). The wording is the story AC's, approved as written (D1).
// Coaching text (answers, refusals) never lives here: it comes from the API.
export const CHAT_COPY = {
  /** The composer's placeholder and accessible name. */
  placeholder: "Ask about this result…",
  send: "Send",
  /** The grounding note from 768px up, and its short form below. */
  grounding: "Answers are based only on this analysis — no new faults, numbers or drills.",
  groundingShort: "Answers are based only on this analysis.",
  /** The composer's line after `503 llm_unavailable`, until reload. */
  unavailable: "The coach can't answer questions right now. Your result is complete.",
  network: "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop.",
  retry: "Try again",
  /** The accessible name of the chat section. */
  chatLabel: "Chat with the coach",
  /** The footnote under every coach message (Story 6.6); its items come from the API. */
  basedOn: "Based on:",
  /** The accessible name of the suggested prompts row (the prompts themselves come from the API). */
  promptsLabel: "Suggested questions",
} as const;
