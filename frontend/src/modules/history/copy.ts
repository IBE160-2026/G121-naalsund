// History page copy (Story 7.1, FR-16). The title reuses the approved section title "Your analyses";
// the row copy is the shared analysis row's (`@/shared/ui`). Compare copy: Story 7.2 (FR-17, UX-DR49).
export const HISTORY_COPY = {
  title: "Your analyses",
  empty: "No analyses yet.",
  /** The visible text of a row's compare tick. */
  compareTick: "Compare",
  /** The tick's accessible name ("Compare analysis of 9 Nov"). */
  compareTickName: (date: string) => `Compare analysis of ${date}`,
  compareButton: "Compare these two",
} as const;

// Compare page copy (Story 7.2).
export const COMPARE_COPY = {
  title: "Compare analyses",
  noCommon: "These two analyses have no measurement in common.",
  /** Shown for a `validation_error` (a missing or malformed `a`/`b`). */
  chooseTwo: "Choose two analyses to compare.",
  back: "Back to your analyses",
} as const;
