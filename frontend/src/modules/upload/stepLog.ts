// Pure step-log rules (UX-DR32). Step states come only from `progress.steps`; nothing is inferred
// from the client clock.
import type { StepProgress } from "@/shared/api";

import { STEP_NAMES, UPLOAD_COPY as COPY } from "./copy";

export type Circle = "done" | "running" | "pending" | "stopped";

/** The status circle for a step state; `skipped` is drawn as pending. */
export function circleFor(state: StepProgress["state"]): Circle {
  switch (state) {
    case "done":
      return "done";
    case "running":
      return "running";
    case "stopped":
      return "stopped";
    default:
      return "pending";
  }
}

/** Steps in state `done`: the "n" in "n of 5". */
export function doneCount(steps: readonly StepProgress[]): number {
  return steps.filter((s) => s.state === "done").length;
}

/**
 * What changed between two polls, as polite announcements (each change once). `prev` null is the
 * first load: nothing is announced for the state already there. Skipped and unchanged steps say
 * nothing.
 */
export function stepAnnouncements(prev: readonly StepProgress[] | null, next: readonly StepProgress[]): string[] {
  if (prev === null) return [];
  const before = new Map(prev.map((s) => [s.id, s.state]));
  // Several steps can finish between two polls: the count rises step by step ("2 of 5", "3 of 5").
  let done = next.filter((s) => s.state === "done" && before.get(s.id) === "done").length;
  const out: string[] = [];
  for (const step of next) {
    if (before.get(step.id) === step.state) continue;
    const name = STEP_NAMES[step.id];
    if (step.state === "done") out.push(COPY.announce.done(name, ++done));
    else if (step.state === "running") out.push(COPY.announce.running(name));
    else if (step.state === "stopped") out.push(COPY.announce.stopped(name));
  }
  return out;
}

/** The fps coach line, or null before the server has reported fps. Never computed here. */
export function fpsLine(fps: number | null): string | null {
  return fps === null ? null : COPY.fpsLine(Math.round(fps));
}
