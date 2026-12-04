// Swing thread copy (Story 3.5, UX-DR8, UX-DR32, UX-DR33, UX-DR45). Approved as written (D1).
import type { StepProgress } from "@/shared/api";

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
