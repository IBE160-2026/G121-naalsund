// The Evidence model the swing pages register (Story 3.7): every row of the spec's I/O matrix.
import { describe, expect, it, vi } from "vitest";

import type { AnalysisView, EvidenceItem, StepProgress } from "@/shared/api";
import type { EvidenceEntry, EvidenceModel } from "@/shared/evidence";
import { RESULT_FIXTURES } from "@/test/fixtures/results";

import { analysisEvidence, failedEvidence, loadingEvidence, newSwingEvidence } from "./evidence";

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

  it("result: the result's evidence when it is longer, the result subtitle and count, no peek", () => {
    const model = analysisEvidence(view("result", ["done", "done", "done", "done", "done"], FRAMES, ALL));
    expect(model.entries.filter((e) => e.kind === "pin")).toHaveLength(7);
    expect(model.subtitle).toBe("Measured from your clip. Cited pins light up.");
    expect(model.count).toBe(7);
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
        {
          key: "hip_toward_ball",
          label: "Hip movement toward the ball",
          value: 0.07,
          unit: "body_height_ratio",
          display: "+7% of body height",
          band: "high",
          thresholds: { potential: { value: 0.047, display: "5% of body height" }, fault: { value: 0.094, display: "9% of body height" } },
        },
        {
          key: "hand_path_over_top",
          label: "Hand path",
          value: 0.04,
          unit: "body_height_ratio",
          display: "4 cm",
          band: "medium",
          thresholds: { potential: { value: 0.022, display: "2% of body height" }, fault: { value: 0.044, display: "4% of body height" } },
        },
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
    expect(model.subtitle).toBe("Measured from your clip. Cited pins light up.");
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
    expect(model.subtitle).toBe("Measured from your clip. Cited pins light up.");
    expect(model.count).toBe(1);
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

// --------------------------------------------------------------------------- Story 4.5: the result section

describe("the result section (Story 4.5)", () => {
  it("early extension: lead frames, legend, measurements with rulers, cited E3, clip checks, other frames, count", () => {
    const model = analysisEvidence(RESULT_FIXTURES.earlyExtension);
    const r = model.result!;
    expect(r.frames.map((e) => e.key)).toEqual(["E1", "E2"]);
    expect(r.legend).toEqual(["your hips at address", "your address pose"]);
    expect(r.measurements.map((m) => `${m.key}:${m.band}`)).toEqual(["E3:high", "E4:high", "E5:medium", "E6:low"]);
    expect(r.measurements[0]).toMatchObject({ n: 3, display: "7% of body height", ruleDisplay: "9% of body height", value: 0.07, possible: false });
    expect(r.measurements[0].ruler?.value_display).toBe("7%");
    expect(r.cited).toBe("E3");
    expect(r.clipChecks).toMatchObject({ passed: 5, total: 5, warning: null });
    expect(r.otherFrames.map((e) => e.key)).toEqual(["E7"]);
    expect(model.count).toBe(7);
    expect(model.subtitle).toBe("Measured from your clip. Cited pins light up.");
  });

  it.each([
    ["twoVerifiedFaults", "E3"],
    ["possibleFault", "E3"],
    ["noFaultWithObservation", "E4"],
    ["noFaultNoObservation", "E3"],
  ] as const)("%s: cites %s by default", (name, key) => {
    expect(analysisEvidence(RESULT_FIXTURES[name]).result!.cited).toBe(key);
  });

  it("a verified main fault cites its deciding measurement, even when it is not the first", () => {
    const v = structuredClone(RESULT_FIXTURES.twoVerifiedFaults);
    v.result!.main_finding = "loss_of_posture";
    expect(analysisEvidence(v).result!.cited).toBe("E4");
  });

  it("a possible fault marks its measurement for the potential tick; nothing else", () => {
    const r = analysisEvidence(RESULT_FIXTURES.possibleFault).result!;
    expect(r.measurements.map((m) => m.possible)).toEqual([true, false, false, false]);
  });

  it("60 fps: the warn check counts as passed and the warning line is carried; bands as given", () => {
    const r = analysisEvidence(RESULT_FIXTURES.sixtyFps).result!;
    expect(r.clipChecks.passed).toBe(5);
    expect(r.clipChecks.items.find((c) => c.key === "fps")?.outcome).toBe("warn");
    expect(r.clipChecks.warning).toContain("Filmed at 60 fps");
    expect(r.measurements.some((m) => m.band === "high")).toBe(false);
  });

  it("an old result: measurements without ruler", () => {
    const r = analysisEvidence(RESULT_FIXTURES.oldResult).result!;
    expect(r.measurements).toHaveLength(4);
    expect(r.measurements.every((m) => m.ruler === undefined)).toBe(true);
  });

  it("over the top: the lead frames' dashed downswing path gets its legend line", () => {
    const v = structuredClone(RESULT_FIXTURES.earlyExtension);
    v.result!.main_finding = "over_the_top";
    v.result!.faults = [
      { ...v.result!.faults[0], key: "over_the_top", deciding_measurement: "hand_path_over_top", chain: [{ role: "fault", label: "x", likely: false, evidence_ids: ["E7", "E2", "E5"] }] },
    ];
    const r = analysisEvidence(v).result!;
    expect(r.frames.map((e) => e.key)).toEqual(["E7", "E2"]);
    expect(r.legend).toEqual(["your hips at address", "your address pose", "downswing hand path"]);
    expect(r.cited).toBe("E5");
  });

  it("no dashed overlay in the lead frames: no legend", () => {
    const v = structuredClone(RESULT_FIXTURES.earlyExtension);
    v.result!.key_frames = v.result!.key_frames.map((k) => ({ ...k, overlay: k.overlay.filter((o) => o.style === "solid") }));
    expect(analysisEvidence(v).result!.legend).toEqual([]);
  });

  it("the count is the evidence items with a valid E<n> ID", () => {
    const v = structuredClone(RESULT_FIXTURES.earlyExtension);
    v.result!.evidence = [...v.result!.evidence, { id: "frame-x", kind: "key_frame", event: "top", label: "Odd" }];
    expect(analysisEvidence(v).count).toBe(7);
  });

  it("cold load and load failure models", () => {
    const loading = loadingEvidence();
    expect(shape(loading)).toEqual(["placeholder Address frame", "placeholder Impact frame", "placeholder Measurement"]);
    expect(loading.subtitle).toBe("0 pins · Nothing measured yet.");
    expect(loading.failed).toBeUndefined();
    const retry = vi.fn();
    const failed = failedEvidence(retry);
    expect(failed.entries).toEqual([]);
    failed.failed!.onRetry();
    expect(retry).toHaveBeenCalledOnce();
  });
});

describe("pin and citation targets (Story 4.6)", () => {
  it("every item with a valid E<n> has a target: measurements with value and band, frames with their time", () => {
    const model = analysisEvidence(RESULT_FIXTURES.earlyExtension);
    expect(model.targets).toEqual({
      E1: { n: 1, name: "Evidence 1, address frame, 0.86 s" },
      E2: { n: 2, name: "Evidence 2, impact frame, 2.07 s" },
      E3: { n: 3, name: "Evidence 3, hip movement toward the ball, 7% of body height, confidence high" },
      E4: { n: 4, name: "Evidence 4, posture angle change, 6°, confidence high" },
      E5: { n: 5, name: "Evidence 5, hand path over the top, 1% of body height, confidence medium" },
      E6: { n: 6, name: "Evidence 6, trail hip sway, 4°, confidence low" },
      E7: { n: 7, name: "Evidence 7, top frame, 1.40 s" },
    });
  });

  it("the band is the measurement's own (60 fps: medium)", () => {
    expect(analysisEvidence(RESULT_FIXTURES.sixtyFps).targets!.E3.name).toBe(
      "Evidence 3, hip movement toward the ball, 7% of body height, confidence medium",
    );
  });

  it("an invalid ID has no target; an item that cannot be joined keeps the plain pin name", () => {
    const v = structuredClone(RESULT_FIXTURES.earlyExtension);
    v.result!.evidence = [
      ...v.result!.evidence.filter((e) => e.id !== "E6"),
      { id: "frame-x", kind: "key_frame", event: "top", label: "Odd", t_ms: 100 },
      { id: "E8", kind: "key_frame", event: "top", label: "Top of backswing" },
    ];
    v.result!.measurements = v.result!.measurements.filter((m) => m.key !== "hand_path_over_top");
    const targets = analysisEvidence(v).targets!;
    expect(Object.keys(targets)).not.toContain("frame-x");
    expect(targets.E5).toEqual({ n: 5, name: "Evidence 5, hand path over the top" });
    expect(targets.E8).toEqual({ n: 8, name: "Evidence 8, top of backswing" });
  });

  it("only a finished result has targets", () => {
    expect(loadingEvidence().targets).toBeUndefined();
    expect(analysisEvidence(view("running", ["done", "done", "running"], ALL)).targets).toBeUndefined();
  });
});
