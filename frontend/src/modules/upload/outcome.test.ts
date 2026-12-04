import { describe, expect, it } from "vitest";

import type { AnalysisResult, AnalysisView, FaultItem, ReasonItem } from "@/shared/api";

import { OUTCOME_COPY } from "./copy";
import {
  analysedSeconds,
  completionAnnouncement,
  failureAnnouncement,
  countWord,
  guideStepNumber,
  outcomeOf,
  systemLineText,
  verdictOf,
} from "./outcome";

const GUIDE_STEPS = ["view", "position", "distance", "frame-rate", "framing", "one-swing-light"];

function fault(key: string, label: string, band: FaultItem["band"]): FaultItem {
  return { key, label, band, outcome: "verified", chain: [], deciding_measurement: "hip_toward_ball", drill: null, mobility: null };
}

function result(overrides: Partial<AnalysisResult> = {}): AnalysisResult {
  return {
    clip: null,
    clip_checks: [],
    events: [],
    evidence: [],
    faults: [],
    film_better: [],
    fps_warning: null,
    key_frames: [],
    main_finding: null,
    measurements: [],
    observation: null,
    pose_backend: "mediapipe",
    reasons: [],
    rules_hash: "x",
    schema_version: 1,
    step_timings: [],
    ...overrides,
  };
}

const reason = (code: ReasonItem["code"], guide_step: string): ReasonItem => ({
  code,
  guide_step,
  label: code,
  detail: `${code} detail`,
});

function view(overrides: Partial<AnalysisView> = {}): AnalysisView {
  return {
    id: "a",
    status: "result",
    created_at: "2026-12-04T18:02:00Z",
    started_at: "2026-12-04T18:03:00.000Z",
    finished_at: "2026-12-04T18:03:41.400Z",
    clip: { clip_id: "c", original_filename: "7-iron_dtl.mov", duration_ms: 3800 },
    progress: { steps: [], partial_evidence: [], fps: null, fps_warning: null },
    fps: null,
    fps_warning: null,
    slow: false,
    result: result(),
    ...overrides,
  };
}

describe("countWord", () => {
  it("capitalises 1–12 as words and keeps other counts as digits", () => {
    expect(countWord(1)).toBe("One");
    expect(countWord(3)).toBe("Three");
    expect(countWord(12)).toBe("Twelve");
    expect(countWord(13)).toBe("13");
    expect(countWord(0)).toBe("0");
  });

  it("builds the count lines", () => {
    expect(OUTCOME_COPY.rejectionLead(3)).toBe("I won't guess from this clip. Three things got in the way:");
    expect(OUTCOME_COPY.rejectionLead(1)).toBe("I won't guess from this clip. One thing got in the way:");
    expect(OUTCOME_COPY.announce.rejection(2)).toBe("Cannot analyse. Two things got in the way.");
  });
});

describe("guideStepNumber", () => {
  it("is the slug's 1-based position in guide_steps", () => {
    expect(guideStepNumber("view", GUIDE_STEPS)).toBe(1);
    expect(guideStepNumber("frame-rate", GUIDE_STEPS)).toBe(4);
    expect(guideStepNumber("framing", GUIDE_STEPS)).toBe(5);
  });

  it("is null without config or for an unknown slug; the link then has no number", () => {
    expect(guideStepNumber("view", undefined)).toBeNull();
    expect(guideStepNumber("nope", GUIDE_STEPS)).toBeNull();
    expect(OUTCOME_COPY.guideLink(null)).toBe("Filming guide ›");
    expect(OUTCOME_COPY.guideLink(4)).toBe("Filming guide · step 4 ›");
  });
});

describe("systemLineText", () => {
  it("names the clip, its length and the whole seconds analysed", () => {
    expect(analysedSeconds(view())).toBe(41);
    expect(systemLineText(view())).toBe("Clip received · 7-iron_dtl.mov · 3.8 s · analysed in 41 s");
  });

  it("leaves out parts whose data is missing", () => {
    expect(systemLineText(view({ clip: null }))).toBe("Clip received · analysed in 41 s");
    expect(systemLineText(view({ started_at: null }))).toBe("Clip received · 7-iron_dtl.mov · 3.8 s");
    expect(systemLineText(view({ clip: null, finished_at: null }))).toBe("Clip received");
  });
});

describe("verdictOf", () => {
  it("names the main finding's fault with its band", () => {
    const r = result({ main_finding: "early_extension", faults: [fault("loss_of_posture", "Loss of posture", "low"), fault("early_extension", "Early extension", "medium")] });
    expect(verdictOf(r)).toEqual({ kind: "fault", label: "Early extension", band: "medium" });
  });

  it("reads no_fault as no verified fault, and invents nothing for an unknown key", () => {
    expect(verdictOf(result({ main_finding: "no_fault" }))).toEqual({ kind: "no_fault" });
    expect(verdictOf(result({ main_finding: "sway", faults: [fault("early_extension", "Early extension", "high")] }))).toBeNull();
    expect(verdictOf(null)).toBeNull();
  });
});

describe("completionAnnouncement", () => {
  it("announces a rejection with its reason count", () => {
    const v = view({ status: "rejection", result: result({ reasons: [reason("not_dtl", "view"), reason("fps_below_30", "frame-rate"), reason("body_out_of_frame", "framing")] }) });
    expect(completionAnnouncement(v)).toBe("Cannot analyse. Three things got in the way.");
    expect(completionAnnouncement(view({ status: "rejection", result: result({ reasons: [reason("not_dtl", "view")] }) }))).toBe(
      "Cannot analyse. One thing got in the way.",
    );
  });

  it("announces a result as the verdict line", () => {
    const r = result({ main_finding: "early_extension", faults: [fault("early_extension", "Early extension", "medium")] });
    expect(completionAnnouncement(view({ result: r }))).toBe("Early extension, confidence: medium.");
    expect(completionAnnouncement(view({ result: result({ main_finding: "no_fault" }) }))).toBe("No verified fault found.");
  });

  it("says nothing for other statuses", () => {
    expect(completionAnnouncement(view({ status: "failed" }))).toBeNull();
    expect(completionAnnouncement(view({ status: "running" }))).toBeNull();
    expect(outcomeOf(view({ status: "failed" }))).toBeNull();
    expect(outcomeOf(view({ status: "rejection" }))).toBe("rejection");
  });
});

describe("failureAnnouncement", () => {
  it("announces a failed analysis with the coach's failure message, and nothing else", () => {
    expect(failureAnnouncement(view({ status: "failed" }))).toBe(
      "Something went wrong on my side, not with your clip. Nothing was analysed.",
    );
    expect(failureAnnouncement(view({ status: "rejection" }))).toBeNull();
    expect(failureAnnouncement(view({ status: "running" }))).toBeNull();
  });
});
