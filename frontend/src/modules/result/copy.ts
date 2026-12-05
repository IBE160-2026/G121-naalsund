// UI copy of the result slice (Story 4.7). Only fixed interface wording lives here (EXPERIENCE.md
// voice, approved as written, D1); every fault name, lead line, feel cue, measurement label and
// display comes from the `AnalysisResult` the engine snapshotted from `rules.yaml` (AR-28).
import type { ConfidenceLevel } from "@/shared/evidence";

export const RESULT_COPY = {
  /** Joined after the fault's lead line: `${lead}, ${phrase}.` (the same wording as `coach.band_phrases`). */
  bandPhrase: {
    high: "and I'm sure of it",
    medium: "I'm fairly sure",
    low: "but I can't be sure from this clip",
  } satisfies Record<ConfidenceLevel, string>,
  verifiedFault: "Verified fault",
  rule: (display: string) => `rule: ${display}`,
  feelCue: "Feel cue",
  /** "Feel cue · check it in the impact frame " followed by the frame's citation. */
  feelCueCheck: (frame: string) => `Feel cue · check it in the ${frame} `,
  readExplanation: "Read my full explanation",
  words: (n: number) => `· ${n} ${n === 1 ? "word" : "words"}`,
  mockMode: "Mock mode",
  /** The low band's film-better link; without a step number while `/api/config` is not loaded. */
  guideLink: (step: number | null) => (step === null ? "Filming guide ›" : `Filming guide · step ${step} ›`),
  guideHref: (slug: string) => `/guide/${slug}`,
  /** The no-fault answer (the same words as the upload slice's `OUTCOME_COPY.announce.noFault`, without the full stop); Story 4.9 extends it. */
  noFault: "No verified fault found",
} as const;
