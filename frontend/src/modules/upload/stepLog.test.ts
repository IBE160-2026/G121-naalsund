import { describe, expect, it } from "vitest";

import type { StepProgress } from "@/shared/api";

import { UPLOAD_COPY } from "./copy";
import { clockTime, seconds, threadDate } from "./format";
import { circleFor, doneCount, fpsLine, stepAnnouncements } from "./stepLog";

type State = StepProgress["state"];
const IDS: StepProgress["id"][] = ["pose", "events", "measurements", "rules", "explanation"];
const steps = (...states: State[]): StepProgress[] => IDS.map((id, i) => ({ id, state: states[i], detail: null }));

describe("circleFor", () => {
  it.each<[State, string]>([
    ["done", "done"],
    ["running", "running"],
    ["pending", "pending"],
    ["stopped", "stopped"],
    ["skipped", "pending"],
  ])("%s → %s", (state, circle) => {
    expect(circleFor(state)).toBe(circle);
  });
});

describe("doneCount / progress", () => {
  it("counts only done steps", () => {
    expect(doneCount(steps("pending", "pending", "pending", "pending", "pending"))).toBe(0);
    expect(doneCount(steps("done", "running", "pending", "pending", "pending"))).toBe(1);
    expect(doneCount(steps("stopped", "skipped", "skipped", "skipped", "skipped"))).toBe(0);
    expect(doneCount(steps("done", "done", "done", "done", "done"))).toBe(5);
    expect(UPLOAD_COPY.progress(3)).toBe("3 of 5");
  });
});

describe("stepAnnouncements", () => {
  const queued = steps("pending", "pending", "pending", "pending", "pending");
  const poseRunning = steps("running", "pending", "pending", "pending", "pending");
  const poseDone = steps("done", "running", "pending", "pending", "pending");

  it("announces nothing on first load", () => {
    expect(stepAnnouncements(null, poseDone)).toEqual([]);
  });

  it("announces a start, a done with the count, and a stop", () => {
    expect(stepAnnouncements(queued, poseRunning)).toEqual(["Pose started."]);
    expect(stepAnnouncements(poseRunning, poseDone)).toEqual(["Pose done. 1 of 5.", "Swing events started."]);
    expect(stepAnnouncements(poseRunning, steps("stopped", "skipped", "skipped", "skipped", "skipped"))).toEqual([
      "Pose stopped.",
    ]);
  });

  it("counts up when several steps finish between two polls", () => {
    expect(stepAnnouncements(poseDone, steps("done", "done", "done", "running", "pending"))).toEqual([
      "Swing events done. 2 of 5.",
      "Measurements done. 3 of 5.",
      "Rule table started.",
    ]);
  });

  it("announces each change once (an unchanged poll says nothing)", () => {
    expect(stepAnnouncements(poseDone, poseDone)).toEqual([]);
    expect(stepAnnouncements(poseDone, steps("done", "running", "pending", "pending", "pending"))).toEqual([]);
  });
});

describe("fpsLine", () => {
  it("is null until the server reports fps", () => {
    expect(fpsLine(null)).toBeNull();
  });

  it("rounds the server's fps", () => {
    expect(fpsLine(119.6)).toBe("Got it — a clean down-the-line clip at 120 fps. Watching now.");
    expect(fpsLine(60)).toContain("60 fps");
  });
});

describe("format", () => {
  it("formats local 24-hour times, the thread date and lengths", () => {
    const at = new Date(2026, 11, 4, 9, 5).toISOString();
    expect(clockTime(at)).toBe("09:05");
    expect(clockTime(new Date(2026, 11, 4, 18, 30).toISOString())).toBe("18:30");
    expect(threadDate(at)).toBe("Fri 4 Dec 2026");
    expect(seconds(3800)).toBe("3.8 s");
  });
});
