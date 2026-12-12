// Swing thread copy (Story 3.5, UX-DR8, UX-DR32, UX-DR33, UX-DR45). Approved as written (D1).
import type { StepProgress, UploadLimits } from "@/shared/api";

export const STEP_NAMES: Record<StepProgress["id"], string> = {
  pose: "Pose",
  events: "Swing events",
  measurements: "Measurements",
  rules: "Rule table",
  explanation: "Explanation",
};

export const STEP_COUNT = 5;

export const UPLOAD_COPY = {
  /** The coach's request line (mockup 02-upload). */
  request: "Ready when you are. Send me one swing, filmed down the line, from behind.",
  /** Once Pose has reported the engine-read fps (rounded). */
  fpsLine: (fps: number) => `Got it — a clean down-the-line clip at ${fps} fps. Watching now.`,
  slow: "This is taking longer than it should. I'm still watching.",
  network: "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop.",
  retry: "Try again",
  /** The header meta while the analysis is queued or running. */
  analysing: "Analysing…",
  /** The header title before the analysis has loaded (the date replaces it). */
  loadingTitle: "Swing",
  progress: (done: number) => `${done} of ${STEP_COUNT}`,
  stepLogLabel: "Analysis steps",
  /** The screen-reader word next to each status circle. */
  stateWord: {
    done: "done",
    running: "in progress",
    pending: "not started",
    stopped: "stopped",
    /** Drawn as pending, but read as what it is. */
    skipped: "skipped",
  },
  announce: {
    done: (name: string, done: number) => `${name} done. ${done} of ${STEP_COUNT}.`,
    running: (name: string) => `${name} started.`,
    stopped: (name: string) => `${name} stopped.`,
  },
} as const;

/** Where the library-full message links (Epic 5 builds the page). */
export const LIBRARY_HREF = "/library";

/** The upload limits the copy is built from (always from `/api/config`, never a literal here). */
type Limits = UploadLimits;

const formatList = (limits: Limits) => limits.formats.join(" or ");

/** New swing page copy (Story 3.6, UX-DR30, UX-DR31). Approved as written (D1). */
export const NEW_SWING_COPY = {
  title: "New swing",
  dropTitle: "Drop your swing clip here",
  dropLinePrefix: "or ",
  chooseFile: "choose a file",
  dropLineSuffix: (limits: Limits) => ` · ${formatList(limits)} · max ${limits.max_clip_seconds} s`,
  libraryNote: "Goes into your swing library",
  libraryDetail: "Stored on the AIcoach server until you delete it. Only you can see it.",
  guideLink: "Open the full filming guide",
  checklistLabel: "Before you film",
  refusal: {
    format: (limits: Limits) => `I read ${formatList(limits)} files.`,
    tooLong: (seconds: number, limits: Limits) =>
      `That clip is ${seconds} s. I can read up to ${limits.max_clip_seconds} s — trim it and send it again.`,
    tooLongUnknown: (limits: Limits) =>
      `That clip is longer than ${limits.max_clip_seconds} s. Trim it and send it again.`,
    noVideo: (limits: Limits) => `I couldn't find a video in that file. Send an ${formatList(limits)} clip.`,
    tooLarge: (limits: Limits) => `That file is over ${limits.max_upload_mb} MB. Trim it and send it again.`,
    libraryFull: (limits: Limits) =>
      `Your swing library is full (${limits.max_clips_per_player} clips). Delete a clip before sending a new one.`,
    unknown: "Couldn't send that clip. Try again.",
  },
  libraryLink: "Go to your swing library",
  preview: {
    length: (seconds: number, limits: Limits) => `${seconds.toFixed(1)} s of ${limits.max_clip_seconds} s`,
    coach: "Looks right. Send it when you're ready.",
    send: "Send to the coach",
    chooseDifferent: "Choose a different clip",
  },
  /** The accessible name of the hidden file input. */
  inputLabel: "Swing clip",
} as const;

const pins = (n: number) => (n === 1 ? "1 pin" : `${n} pins`);

/** Evidence panel copy for the swing pages (Story 3.7, UX-DR11, UX-DR12). Approved as written (D1). */
export const EVIDENCE_COPY = {
  /** The placeholders, in panel order. */
  address: "Address frame",
  impact: "Impact frame",
  measurement: "Measurement",
  /** A placeholder's status while the step that fills it runs. */
  drawing: "drawing lines…",
  measuring: "measuring…",
  /** The subtitle: no pins yet; pins while the analysis runs; pins once it has ended. */
  none: "0 pins · Nothing measured yet.",
  soFar: (n: number) => `${pins(n)} so far`,
  total: (n: number) => pins(n),
  /** The subtitle of a finished result (Story 4.5); the count sits in the header. */
  result: "Measured from your clip. Cited pins light up.",
} as const;

const NUMBER_WORDS = [
  "One",
  "Two",
  "Three",
  "Four",
  "Five",
  "Six",
  "Seven",
  "Eight",
  "Nine",
  "Ten",
  "Eleven",
  "Twelve",
] as const;

/**
 * "Three": a count that starts a sentence, as a capitalised word for 1–12 (11 reason codes exist);
 * any other count stays a digit.
 */
export function countWord(n: number): string {
  return Number.isInteger(n) && n >= 1 && n <= NUMBER_WORDS.length ? NUMBER_WORDS[n - 1] : String(n);
}

const thingsInTheWay = (n: number) => (n === 1 ? "One thing got in the way" : `${countWord(n)} things got in the way`);

/** The parts of the collapsed upload exchange; a missing part is left out. */
type SystemLineParts = { fileName: string | null; length: string | null; analysedSeconds: number | null };

/** Outcome copy in the thread (Story 3.8, UX-DR34, UX-DR35). Approved as written (D1). */
export const OUTCOME_COPY = {
  rejectionTitle: "Cannot analyse",
  rejectionLead: (n: number) => `I won't guess from this clip. ${thingsInTheWay(n)}:`,
  /** The guide link on a reason row; without a step number while `/api/config` is not loaded. */
  guideLink: (step: number | null) => (step === null ? "Filming guide ›" : `Filming guide · step ${step} ›`),
  filmAgain: "Film again",
  filmAgainHref: "/swing/new",
  rejectionFooter: "No result was made. The clip is in your swing library; delete it there if you don't need it.",
  /** "Clip received · 7-iron_dtl.mov · 3.8 s · analysed in 41 s". */
  systemLine: ({ fileName, length, analysedSeconds }: SystemLineParts) =>
    ["Clip received", fileName, length, analysedSeconds === null ? null : `analysed in ${analysedSeconds} s`]
      .filter((part): part is string => part !== null)
      .join(" · "),
  /** The result header's meta: "Analysed in 41 s · 120 fps · down the line"; missing parts dropped. */
  resultMeta: ({ analysedSeconds, fps }: { analysedSeconds: number | null; fps: number | null }) =>
    [analysedSeconds === null ? null : `Analysed in ${analysedSeconds} s`, fps === null ? null : `${fps} fps`, "down the line"]
      .filter((part): part is string => part !== null)
      .join(" · "),
  outdated: "This result was made by an older version of AIcoach and can't be shown.",
  announce: {
    rejection: (n: number) => `Cannot analyse. ${thingsInTheWay(n)}.`,
    fault: (label: string, confidence: string | null) => (confidence === null ? `${label}.` : `${label}, ${confidence}.`),
    noFault: "No verified fault found.",
  },
} as const;

/** Failed-analysis copy in the thread (Story 3.9). Approved as written (D1). */
export const FAILED_COPY = {
  /** The coach message; also the polite announcement on a live failure. */
  message: "Something went wrong on my side, not with your clip. Nothing was analysed.",
  tryAgain: "Try again",
  newSwing: "New swing",
  newSwingHref: "/swing/new",
  /** Under the actions after `409 retry_not_allowed`. */
  retryNotAllowed: "I can't run this clip again. Send it as a new swing.",
} as const;
