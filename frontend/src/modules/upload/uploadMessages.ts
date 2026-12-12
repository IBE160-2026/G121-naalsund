// The inline message for a refused or failed upload: a client pre-check refusal, a server error
// code, or a network failure. Coach-voice copy from `copy.ts`, numbers from config.
import type { ClientErrorCode, UploadLimits } from "@/shared/api";

import { NEW_SWING_COPY as COPY, UPLOAD_COPY } from "./copy";
import { type Refusal, isKnownLength } from "./precheck";

/** What went wrong with a send. */
export type UploadProblem = Refusal | { kind: "server"; code: ClientErrorCode } | { kind: "network" };

/** `retry`: "Try again" re-sends the same file. `library`: link to the swing library. */
export type UploadMessage = { text: string; action: "retry" | "library" | null };

type Context = {
  /** The browser-read length of the clip, when known. */
  browserSeconds: number | null;
  limits: UploadLimits;
};

function tooLong(seconds: number | null, limits: UploadLimits): string {
  // A rounded length not above the limit ("That clip is 15 s. I can read up to 15 s") would contradict
  // itself, so it gets the line without a number.
  if (!isKnownLength(seconds)) return COPY.refusal.tooLongUnknown(limits);
  const rounded = Math.round(seconds);
  return rounded > limits.max_clip_seconds
    ? COPY.refusal.tooLong(rounded, limits)
    : COPY.refusal.tooLongUnknown(limits);
}

export function refusalMessage(problem: UploadProblem, { browserSeconds, limits }: Context): UploadMessage {
  switch (problem.kind) {
    case "format":
      return { text: COPY.refusal.format(limits), action: null };
    case "too_long":
      return { text: tooLong(problem.seconds, limits), action: null };
    case "too_large":
      return { text: COPY.refusal.tooLarge(limits), action: null };
    case "network":
      return { text: UPLOAD_COPY.network, action: "retry" };
    case "server":
      switch (problem.code) {
        case "unsupported_format":
          return { text: COPY.refusal.format(limits), action: null };
        case "no_video_stream":
          return { text: COPY.refusal.noVideo(limits), action: null };
        case "clip_too_long":
          return { text: tooLong(browserSeconds, limits), action: null };
        case "upload_too_large":
          return { text: COPY.refusal.tooLarge(limits), action: null };
        case "library_full":
          return { text: COPY.refusal.libraryFull(limits), action: "library" };
        default:
          return { text: COPY.refusal.unknown, action: "retry" };
      }
  }
}
