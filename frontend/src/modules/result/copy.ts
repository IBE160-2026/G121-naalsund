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
  /** The no-fault answer (the same words as the upload slice's `OUTCOME_COPY.announce.noFault`, without the full stop; `coach.ui_copy.no_fault_title`). */
  noFault: "No verified fault found",
  // Story 4.8: the fault chain and the exercise card (mockup 04 coach lines; DESIGN.md Fault chain,
  // Exercise card). The medical notice is never here: it comes from the result (`mobility.notice`).
  whyLabel: (fault: string) => `Why · ${fault}`,
  whyIntro: "Here's how it connects, from cause to what you see.",
  chainRole: {
    cause: "Likely cause",
    mechanism: "Mechanism",
    fault: "Fault · verified",
  },
  chainLegend: "Dashed = inferred from a pointer, not measured directly.",
  practiseLabel: (fault: string) => `Practise · ${fault}`,
  /** One verified fault: the whole line; several: without "Nothing else this bucket." */
  practiseIntro: (several: boolean) =>
    several ? "One drill and one mobility exercise." : "One drill and one mobility exercise. Nothing else this bucket.",
  drillFor: (fault: string) => `Drill · for ${fault}`,
  mobilityFor: "Mobility · for the likely cause",
  // Story 4.9: Also checked, the unverified observation and the no-fault answer (mockup 04, story
  // ACs approved as written, D1). The label, no-drill and no-observation lines are `coach.ui_copy`.
  alsoChecked: "Also checked",
  otherFaults: (n: number) => `${n} other ${n === 1 ? "fault" : "faults"} in my rule table`,
  status: {
    possible: "possible",
    notFound: "not found",
  },
  /** "Posture angle change: 6°, below the 30° fault line." */
  faultLine: (label: string, display: string, side: "below" | "above", fault: string) =>
    `${label}: ${display}, ${side} the ${fault} fault line.`,
  noDrillShort: "No drill.",
  unverifiedLabel: "Unverified — confirm with a coach",
  noDrill: "No drill: this is not in my rule table.",
  noFaultLineWithObservation: "None of my three rules fired. That's a real answer, so I won't invent a drill.",
  noFaultLineNoObservation:
    "None of my three rules fired, and nothing else stood out that I can measure. That's a real answer.",
  checked: (list: readonly string[]) => `Checked: ${list.join(" · ")}`,
  possibleTag: " (possible)",
  // Story 4.10: the jump chips under the result header (mockup 04); Story 6.5 adds "Ask the coach"
  // and the no-fault "Ask the coach about this", both shown only while chat is on.
  jumpTo: "Jump to",
  jump: {
    verdict: "Verdict",
    why: "Why",
    practise: "Practise",
    alsoChecked: "Also checked",
    askCoach: "Ask the coach",
    askCoachAbout: "Ask the coach about this",
  },
  /** "Verdict · {fault}": a chip label (several faults) and every per-fault focus heading. */
  jumpWithFault: (label: string, fault: string) => `${label} · ${fault}`,
  // Story 4.11: the phone result's row from the feel cue to the exercises (mockup 03, story AC).
  practiseNext: "Next: what to practise",
  /** "1 drill · 1 mobility", "2 drills · 2 mobility"; zero parts are dropped ("mobility" is uncountable). */
  practiseCount: (drills: number, mobility: number) =>
    [drills > 0 ? `${drills} ${drills === 1 ? "drill" : "drills"}` : null, mobility > 0 ? `${mobility} mobility` : null]
      .filter((part): part is string => part !== null)
      .join(" · "),
} as const;
