// The Evidence model the swing pages register (Story 3.7): every row of the spec's I/O matrix.
import { describe, expect, it } from "vitest";

import type { AnalysisView, EvidenceItem, StepProgress } from "@/shared/api";
import type { EvidenceEntry, EvidenceModel } from "@/shared/evidence";

import { analysisEvidence, newSwingEvidence } from "./evidence";

const IDS: StepProgress["id"][] = ["pose", "events", "measurements", "rules", "explanation"];
const steps = (...states: StepProgress["state"][]): StepProgress[] =>
  IDS.map((id, i) => ({ id, state: states[i] ?? "pending", detail: null }));

const FRAMES: EvidenceItem[] = [
  { id: "E1", kind: "key_frame", event: "address", label: "Address frame" },
  { id: "E2", kind: "key_frame", event: "impact", label: "Impact frame" },
  { id: "E7", kind: "key_frame", event: "top", label: "Top of backswing" },
];
const MEASUREMENTS: EvidenceItem[] = [
  { id: "E3", kind: "measurement", measurement_key: "hip_toward_ball", label: "Hip movement toward the ball" },
  { id: "E4", kind: "measurement", measurement_key: "posture_angle_change", label: "Posture angle change" },
  { id: "E5", kind: "measurement", measurement_key: "hand_path_over_top", label: "Hand path" },
  { id: "E6", kind: "measurement", measurement_key: "trail_hip_sway", label: "Trail hip sway" },
];
// The engine orders partial evidence by ID: E1, E2, E3–E6, E7.
const ALL = [FRAMES[0], FRAMES[1], ...MEASUREMENTS, FRAMES[2]];

function view(status: AnalysisView["status"], stepStates: StepProgress["state"][], items: EvidenceItem[], result?: EvidenceItem[]): AnalysisView {
  return {
    id: "a",
    status,
    created_at: "2026-12-04T18:00:00Z",
    started_at: null,
    finished_at: null,
    clip: null,
    progress: { steps: steps(...stepStates), partial_evidence: items, fps: null, fps_warning: null },
    fps: null,
    fps_warning: null,
    slow: false,
    result: result ? ({ evidence: result } as AnalysisView["result"]) : null,
  };
}

/** A compact picture of the entries: "pin 1 frame", "placeholder Measurement (measuring…)". */
const shape = (model: EvidenceModel) =>
  model.entries.map((e: EvidenceEntry) =>
    e.kind === "pin" ? `pin ${e.n} ${e.layout}` : `placeholder ${e.name}${e.status ? ` (${e.status})` : ""}`,
  );

describe("newSwingEvidence", () => {
  it("pre-upload: the diagram, three placeholders with names only, the 0-pins line, no peek", () => {
    const model = newSwingEvidence();
    expect(model.diagram).toBe(true);
    expect(model.peek).toBe(false);
    expect(model.subtitle).toBe("0 pins · Nothing measured yet.");
    expect(shape(model)).toEqual(["placeholder Address frame", "placeholder Impact frame", "placeholder Measurement"]);
    expect(model.entries.map((e) => e.layout)).toEqual(["frame", "frame", "measurement"]);
  });
});

describe("analysisEvidence", () => {
  it("queued: three placeholders, no status, the 0-pins line, peeking, no diagram", () => {
    const model = analysisEvidence(view("queued", [], []));
    expect(shape(model)).toEqual(["placeholder Address frame", "placeholder Impact frame", "placeholder Measurement"]);
    expect(model.subtitle).toBe("0 pins · Nothing measured yet.");
    expect(model.peek).toBe(true);
    expect(model.diagram).toBe(false);
  });

  it.each([
    ["pose", ["running"]],
    ["events", ["done", "running"]],
  ] as const)("%s running: every placeholder says drawing lines…", (_, states) => {
    const model = analysisEvidence(view("running", [...states], []));
    expect(shape(model)).toEqual([
      "placeholder Address frame (drawing lines…)",
      "placeholder Impact frame (drawing lines…)",
      "placeholder Measurement (drawing lines…)",
    ]);
  });

  it("events done, measurements running: frames pinned in place, Measurement measuring…, top frame last", () => {
    const model = analysisEvidence(view("running", ["done", "done", "running"], FRAMES));
    expect(shape(model)).toEqual(["pin 1 frame", "pin 2 frame", "placeholder Measurement (measuring…)", "pin 7 frame"]);
    expect(model.subtitle).toBe("3 pins so far");
    expect(model.peek).toBe(true);
    const labels = model.entries.flatMap((e) => (e.kind === "pin" ? [`${e.key}:${e.label}`] : []));
    expect(labels).toEqual(["E1:Address frame", "E2:Impact frame", "E7:Top of backswing"]);
  });

  it("measurements done: the Measurement slot is replaced by pins 3–6 in order", () => {
    const model = analysisEvidence(view("running", ["done", "done", "done", "running"], ALL));
    expect(shape(model)).toEqual([
      "pin 1 frame",
      "pin 2 frame",
      "pin 3 measurement",
      "pin 4 measurement",
      "pin 5 measurement",
      "pin 6 measurement",
      "pin 7 frame",
    ]);
    expect(model.subtitle).toBe("7 pins so far");
  });

  it("result: the result's evidence when it is longer, the terminal subtitle, no peek", () => {
    const model = analysisEvidence(view("result", ["done", "done", "done", "done", "done"], FRAMES, ALL));
    expect(model.entries.filter((e) => e.kind === "pin")).toHaveLength(7);
    expect(model.subtitle).toBe("7 pins");
    expect(model.peek).toBe(false);
  });

  it("keeps partial evidence when the result's list is not longer", () => {
    const model = analysisEvidence(view("result", ["done", "done", "done", "done", "done"], ALL, [FRAMES[0]]));
    expect(model.entries.filter((e) => e.kind === "pin")).toHaveLength(7);
  });

  it("singular subtitles: 1 pin so far, 1 pin", () => {
    expect(analysisEvidence(view("running", ["done", "running"], [FRAMES[0]])).subtitle).toBe("1 pin so far");
    expect(analysisEvidence(view("failed", ["done", "stopped"], [FRAMES[0]])).subtitle).toBe("1 pin");
  });

  it("rejection at pose: three placeholders without status, the 0-pins line, no peek", () => {
    const model = analysisEvidence(view("rejection", ["stopped", "skipped", "skipped", "skipped", "skipped"], []));
    expect(shape(model)).toEqual(["placeholder Address frame", "placeholder Impact frame", "placeholder Measurement"]);
    expect(model.subtitle).toBe("0 pins · Nothing measured yet.");
    expect(model.peek).toBe(false);
  });

  it("a finished analysis whose step list still says running shows no status", () => {
    for (const status of ["result", "rejection", "failed"] as const) {
      const model = analysisEvidence(view(status, ["done", "done", "running"], FRAMES));
      expect(shape(model)).toContain("placeholder Measurement");
      expect(analysisEvidence(view(status, ["running"], [])).entries.some((e) => e.kind === "placeholder" && e.status)).toBe(false);
    }
  });

  it("skips an item whose ID is not E<n>, never guessing a number", () => {
    const odd: EvidenceItem = { id: "frame-2", kind: "key_frame", event: "impact", label: "Impact frame" };
    const model = analysisEvidence(view("running", ["done", "done", "running"], [FRAMES[0], odd]));
    expect(shape(model)).toEqual(["pin 1 frame", "placeholder Impact frame (measuring…)", "placeholder Measurement (measuring…)"]);
    expect(model.subtitle).toBe("1 pin so far");
  });
});

// --------------------------------------------------------------------------- Story 4.4: result frames

type Result = NonNullable<AnalysisView["result"]>;
type Fault = Result["faults"][number];
type Frame = Result["key_frames"][number];

const RESULT_FRAMES: EvidenceItem[] = [
  { id: "E1", kind: "key_frame", event: "address", label: "Address frame", t_ms: 530 },
  { id: "E2", kind: "key_frame", event: "impact", label: "Impact frame", t_ms: 2070 },
  { id: "E7", kind: "key_frame", event: "top", label: "Top frame", t_ms: 1400 },
];
const RESULT_ITEMS = [RESULT_FRAMES[0], RESULT_FRAMES[1], ...MEASUREMENTS, RESULT_FRAMES[2]];
const KEY_FRAMES: Frame[] = (["address", "top", "impact"] as const).map((event) => ({
  event,
  image: `keyframes/${event}.jpg`,
  width: 1080,
  height: 1920,
  overlay:
    event === "impact"
      ? [
          { kind: "segment", role: "pose", start: { x: 0.5, y: 0.2 }, end: { x: 0.4, y: 0.5 }, style: "solid" },
          {
            kind: "arrow",
            role: "dimension",
            start: { x: 0.4, y: 0.5 },
            end: { x: 0.45, y: 0.5 },
            style: "solid",
            label: "+7% of body height",
          },
        ]
      : [{ kind: "segment", role: "pose", start: { x: 0.5, y: 0.2 }, end: { x: 0.4, y: 0.5 }, style: "solid" }],
}));

function fault(key: string, measurement: Fault["deciding_measurement"], cited: string[]): Fault {
  const link = (role: "cause" | "mechanism" | "fault") => ({ role, label: role, likely: role === "cause", evidence_ids: cited });
  return {
    key,
    label: key,
    outcome: "verified",
    band: "high",
    deciding_measurement: measurement,
    chain: [link("cause"), link("mechanism"), link("fault")],
    drill: null,
    mobility: null,
  };
}

function resultView(mainFinding: string, faults: Fault[], id = "a1"): AnalysisView {
  const base = view("result", ["done", "done", "done", "done", "done"], RESULT_ITEMS);
  return {
    ...base,
    id,
    result: {
      evidence: RESULT_ITEMS,
      key_frames: KEY_FRAMES,
      faults,
      main_finding: mainFinding,
      measurements: [
        { key: "hip_toward_ball", label: "Hip movement toward the ball", display: "+7% of body height" },
        { key: "hand_path_over_top", label: "Hand path", display: "4 cm" },
      ],
    } as unknown as Result,
  };
}

const frameKeys = (model: EvidenceModel) =>
  model.entries.flatMap((e) => (e.kind === "pin" && e.layout === "frame" ? [`${e.key}${e.frame ? "+frame" : ""}`] : []));

describe("analysisEvidence for a finished result (Story 4.4)", () => {
  it("early extension: the frame slots are address + impact, each drawing its key frame", () => {
    const model = analysisEvidence(resultView("early_extension", [fault("early_extension", "hip_toward_ball", ["E1", "E2", "E3"])]));
    expect(shape(model)).toEqual([
      "pin 1 frame",
      "pin 2 frame",
      "pin 3 measurement",
      "pin 4 measurement",
      "pin 5 measurement",
      "pin 6 measurement",
      "pin 7 frame",
    ]);
    expect(frameKeys(model)).toEqual(["E1+frame", "E2+frame", "E7+frame"]);
    expect(model.subtitle).toBe("7 pins");
    expect(model.peek).toBe(false);
  });

  it("over the top: the frame slots are top + impact; address follows the measurements", () => {
    const model = analysisEvidence(resultView("over_the_top", [fault("over_the_top", "hand_path_over_top", ["E2", "E5", "E7"])]));
    expect(shape(model).slice(0, 2)).toEqual(["pin 7 frame", "pin 2 frame"]);
    expect(frameKeys(model)).toEqual(["E7+frame", "E2+frame", "E1+frame"]);
    expect(shape(model).at(-1)).toBe("pin 1 frame");
  });

  it("no fault (or an observation only): the slots stay address + impact", () => {
    for (const main of ["no_fault", "early_extension"]) {
      // A main finding that is not a verified fault in the list has no chain to follow.
      const model = analysisEvidence(resultView(main, []));
      expect(frameKeys(model)).toEqual(["E1+frame", "E2+frame", "E7+frame"]);
      expect(shape(model).slice(0, 3)).toEqual(["pin 1 frame", "pin 2 frame", "pin 3 measurement"]);
    }
  });

  it("a main finding whose fault is only possible (no chain): the slots stay address + impact", () => {
    const possible: Fault = { ...fault("early_extension", "hip_toward_ball", []), outcome: "possible", chain: [] };
    const model = analysisEvidence(resultView("early_extension", [possible]));
    expect(frameKeys(model)).toEqual(["E1+frame", "E2+frame", "E7+frame"]);
    expect(shape(model).slice(0, 3)).toEqual(["pin 1 frame", "pin 2 frame", "pin 3 measurement"]);
  });

  it("a result with no evidence: the three placeholders and the 0-pins line", () => {
    const v = resultView("no_fault", []);
    v.progress.partial_evidence = [];
    (v.result as Result).evidence = [];
    const model = analysisEvidence(v);
    expect(shape(model)).toEqual(["placeholder Address frame", "placeholder Impact frame", "placeholder Measurement"]);
    expect(model.subtitle).toBe("0 pins · Nothing measured yet.");
  });

  it("a result with only the impact frame: address placeholder, the impact pin, measurement placeholder", () => {
    const v = resultView("no_fault", []);
    v.progress.partial_evidence = [RESULT_FRAMES[1]];
    (v.result as Result).evidence = [RESULT_FRAMES[1]];
    const model = analysisEvidence(v);
    expect(shape(model)).toEqual(["placeholder Address frame", "pin 2 frame", "placeholder Measurement"]);
    expect(model.subtitle).toBe("1 pin");
  });

  it("frame data: the encoded API URL, size, overlay, name, mono time and alt text", () => {
    const model = analysisEvidence(resultView("early_extension", [fault("early_extension", "hip_toward_ball", ["E1", "E2", "E3"])], "a b/1"));
    const impact = model.entries.find((e) => e.key === "E2");
    if (impact?.kind !== "pin" || !impact.frame) throw new Error("no impact frame");
    expect(impact.frame.src).toBe("/api/analyses/a%20b%2F1/keyframes/impact");
    expect(impact.frame).toMatchObject({ width: 1080, height: 1920, name: "Impact frame", time: "2.07 s" });
    expect(impact.frame.overlay).toBe(KEY_FRAMES[2].overlay);
    expect(impact.frame.alt).toBe(
      "Impact frame, 2.07 s. Body lines. Hip movement toward the ball: +7% of body height, measured from the dashed address line.",
    );
  });

  it("a frame entry without a stored key frame keeps the 3.7 box; measurements never get a frame", () => {
    const v = resultView("no_fault", []);
    (v.result as Result).key_frames = KEY_FRAMES.filter((k) => k.event !== "top");
    const model = analysisEvidence(v);
    expect(frameKeys(model)).toEqual(["E1+frame", "E2+frame", "E7"]);
    expect(model.entries.some((e) => e.kind === "pin" && e.layout === "measurement" && e.frame)).toBe(false);
  });

  it("while queued or running nothing changes: no frames", () => {
    const model = analysisEvidence(view("running", ["done", "done", "running"], RESULT_FRAMES));
    expect(model.entries.some((e) => e.kind === "pin" && e.frame)).toBe(false);
  });
});
