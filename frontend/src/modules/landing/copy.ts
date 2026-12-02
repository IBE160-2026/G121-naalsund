// Landing page copy (Story 1.7, UX-DR44), verbatim from the AC and mockups/01-landing.svg (D1.7).
// [ASSUMPTION] (AR-28): the example copy is static marketing illustration owned by this slice,
// not coaching output, so it does not come from rules.yaml.

export const SIGNUP_HREF = "/signup";
export const GUIDE_HREF = "/guide";

export const HOW_IT_WORKS_ID = "how-it-works";
export const WHEN_IT_SAYS_NO_ID = "when-it-says-no";

export const HERO_COPY = {
  title: "Send one swing. Hear what a coach would tell you.",
  body: "Film one swing down the line. The coach names the fault, says how sure it is, and gives you one drill. Then you can ask it why.",
  createAccount: "Create account",
  guide: "Read the filming guide",
  meta: "For golfers between +2 and 15 handicap. A practice tool, not for competitive rounds.",
} as const;

export const EXAMPLE_COPY = {
  label: "Example result",
  date: "Tue 11 Nov 2026",
  coach: "Coach",
  time: "18:04",
  lead: "Your hips are moving toward the ball through impact. That’s early extension, and I’m sure of it.",
  bodyBefore: "Hips moved ",
  measure: "7% of body height",
  pin: "[3]",
  bodyAfter: " from address to impact. Rule: 4%.",
  feelCue: "It may feel like you stay down, but at impact your hips have moved toward the ball.",
  composer: "Ask about this result…",
  grounding: "Answers are based only on this analysis.",
  evidence: "Evidence",
  pins: "3 pins",
  address: "Address",
  impact: "Impact",
  addressFrame: "Address key frame: hip marked, with a dashed line through it",
  impactFrame: "Impact key frame: hips moved toward the ball",
} as const;

export const MEASUREMENT_COPY = {
  name: "Hip movement toward the ball",
  value: "7%",
  unit: "of body height",
  span: "address → impact",
  rulerLabel: "7% against a rule of 4%, on a scale from 0% to 10%",
  ruler: ["0%", "rule 4%", "10%"],
} as const;

export const CONFIDENCE_WORD = {
  high: "confidence: high",
  medium: "confidence: medium",
  low: "confidence: low",
} as const;

export const LEGEND_COPY = {
  title: "The coach talks. The evidence stays pinned.",
  body: "Every number the coach says links to a pin: the measurement, the key frame it came from, and how sure the app is.",
  rows: {
    coach: { term: "Coach says", text: "Plain language, with a feel cue." },
    measured: { term: "7% of body height", text: "Measured from your clip, pinned." },
    dashed: { term: "Dashed line", text: "Dashed means inferred, not measured." },
  },
  illustration: "Example: the coach’s words with a pinned measurement",
  coachSays: "coach says",
  measuredPinned: "measured, pinned",
  lineBefore: "Your hips moved ",
  lineValue: "7%",
  linePin: "[3]",
  lineAfter: " toward the ball.",
} as const;

export const HOW_IT_WORKS_COPY = {
  title: "One swing fits inside a range session.",
  body: "Film on your phone, send it from the browser, read the answer before your next ball.",
  steps: {
    film: {
      meta: "18:02 · film",
      title: "Film down the line",
      text: "Phone at hand height, 2.4–3.7 m behind you.",
    },
    send: {
      meta: "18:03 · send",
      title: "Send the clip",
      text: "One swing, max 15 s. It goes into your swing library.",
    },
    read: {
      meta: "18:04 · read",
      title: "Read the answer",
      text: "One fault, how sure it is, one drill, one mobility exercise.",
    },
  },
  camera: {
    label: "Top-down view: the phone stands 2.4–3.7 m behind the player, on the target line.",
    distance: "2.4–3.7 m",
    target: "target",
  },
  file: { name: "7-iron_dtl.mov", length: "3.8 s" },
  answer: { fault: "Early extension", drills: "Wall drill · 90/90 hip rotation" },
} as const;

export const FAULTS_COPY = {
  title: "Three faults, checked against a fixed rule table.",
  body: "If your swing shows something else, the coach says “No verified fault found”.",
  faults: [
    {
      key: "early-extension",
      name: "Early extension",
      measure: ["hips toward the ball,", "address → impact"],
      drill: "Drill: Wall drill",
      frame: "Impact key frame: hips moved toward the ball",
    },
    {
      key: "loss-of-posture",
      name: "Loss of posture",
      measure: ["posture angle change,", "downswing vs address"],
      drill: "Drill: Alignment-stick drill",
      frame: "Key frame: the posture angle changes from address to the downswing",
    },
    {
      key: "over-the-top",
      name: "Over the top",
      measure: ["hand path in transition,", "above the backswing"],
      drill: "Drill: Pump drill",
      note: "Capped at medium confidence",
      frame: "Key frame: the hand path in transition runs above the backswing path",
    },
  ],
} as const;

export const HONESTY_COPY = {
  title: "When it can’t tell, it says so.",
  body: "Three answers the coach gives instead of guessing.",
  coach: "Coach",
  cannot: {
    title: "Cannot analyse",
    text: "I won’t guess from this clip. Here’s why:",
    reasons: [
      { reason: "Face-on view detected", step: "Step 1 · Down the line only" },
      { reason: "Feet out of frame", step: "Step 5 · Whole body + club" },
      { reason: "Filmed at 24 fps", step: "Step 4 · 120 fps recommended" },
    ],
  },
  noFault: {
    title: "No verified fault found",
    text: "None of my three rules fired on Nelly’s swing, so I won’t prescribe a drill.",
    unverifiedLabel: "Unverified — confirm with a coach",
    unverified: "Your hips appear to move away from the target in the backswing.",
  },
  refusal: {
    title: "Grounded refusal",
    question: "Should I change my grip as well?",
    answer: "I didn’t measure your grip in this clip, so I can’t tell you. Stick with the wall drill for now, and ask a coach about grip.",
    grounding: "Answers are based only on this analysis.",
  },
} as const;

export const CLOSING_COPY = {
  title: "Your coach is waiting for one swing.",
  body: "Create an account, film a down-the-line clip, and read the answer at the range.",
  createAccount: "Create account",
  privacy: "Your clips are private. Each one stays in your swing library until you delete it.",
  footer:
    "AIcoach is a practice tool — not for use during a competitive round. Mobility exercises are generic guidance, not medical advice.",
  mockMode: "Mock mode",
} as const;
