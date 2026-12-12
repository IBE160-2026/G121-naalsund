// Typed finished-result fixtures (Story 4.5): one `AnalysisView` per result shape the Evidence panel
// must handle. Every display string is what the engine's formatter writes (`formatting.py`:
// `format_display`, `format_short`); the ruler strings follow `measures.ruler_for`. Shared by the
// Evidence tests (band over every fixture, panel order, cited measurement, tray, old result).
import type { AnalysisResult, AnalysisView, EvidenceItem, FaultItem, KeyFrame, MeasurementItem } from "@/shared/api";

type Band = MeasurementItem["band"];
type MeasurementKey = MeasurementItem["key"];

const STEPS: AnalysisView["progress"]["steps"] = (["pose", "events", "measurements", "rules", "explanation"] as const).map(
  (id) => ({ id, state: "done", detail: null }),
);

// --------------------------------------------------------------------------- measurements

type Spec = {
  key: MeasurementKey;
  label: string;
  value: number;
  unit: MeasurementItem["unit"];
  display: string;
  potential: [number, string, string];
  fault: [number, string, string];
  ruler: { value: string; unitLine: string | null; start: [number, string]; end: [number, string] };
};

const SPECS: Record<MeasurementKey, Spec> = {
  hip_toward_ball: {
    key: "hip_toward_ball",
    label: "Hip movement toward the ball",
    value: 0.07,
    unit: "body_height_ratio",
    display: "7% of body height",
    potential: [0.047, "5% of body height", "5%"],
    fault: [0.094, "9% of body height", "9%"],
    ruler: { value: "7%", unitLine: "of body height", start: [0, "0%"], end: [0.1, "10%"] },
  },
  posture_angle_change: {
    key: "posture_angle_change",
    label: "Posture angle change",
    value: 6,
    unit: "deg",
    display: "6°",
    potential: [14.8, "15°", "15°"],
    fault: [29.5, "30°", "30°"],
    ruler: { value: "6°", unitLine: null, start: [0, "0°"], end: [30, "30°"] },
  },
  hand_path_over_top: {
    key: "hand_path_over_top",
    label: "Hand path over the top",
    value: 0.01,
    unit: "body_height_ratio",
    display: "1% of body height",
    potential: [0.022, "2% of body height", "2%"],
    fault: [0.044, "4% of body height", "4%"],
    ruler: { value: "1%", unitLine: "of body height", start: [0, "0%"], end: [0.05, "5%"] },
  },
  trail_hip_sway: {
    key: "trail_hip_sway",
    label: "Trail hip sway",
    value: 4,
    unit: "deg",
    display: "4°",
    potential: [0, "0°", "0°"],
    fault: [-3, "-3°", "-3°"],
    ruler: { value: "4°", unitLine: null, start: [5, "5°"], end: [-5, "-5°"] },
  },
};

const ORDER: MeasurementKey[] = ["hip_toward_ball", "posture_angle_change", "hand_path_over_top", "trail_hip_sway"];

function measurement(key: MeasurementKey, band: Band, withRuler = true): MeasurementItem {
  const s = SPECS[key];
  return {
    key,
    label: s.label,
    value: s.value,
    unit: s.unit,
    display: s.display,
    band,
    thresholds: {
      potential: { value: s.potential[0], display: s.potential[1] },
      fault: { value: s.fault[0], display: s.fault[1] },
    },
    ...(withRuler
      ? {
          ruler: {
            value_display: s.ruler.value,
            unit_line: s.ruler.unitLine,
            start: { value: s.ruler.start[0], display: s.ruler.start[1] },
            end: { value: s.ruler.end[0], display: s.ruler.end[1] },
            potential: { value: s.potential[0], display: s.potential[2] },
            fault: { value: s.fault[0], display: s.fault[2] },
          },
        }
      : {}),
  };
}

// --------------------------------------------------------------------------- evidence and frames

export const FIXTURE_EVIDENCE: EvidenceItem[] = [
  { id: "E1", kind: "key_frame", event: "address", label: "Address frame", frame_index: 52, t_ms: 860 },
  { id: "E2", kind: "key_frame", event: "impact", label: "Impact frame", frame_index: 248, t_ms: 2070 },
  ...ORDER.map(
    (key, i): EvidenceItem => ({
      id: `E${i + 3}`,
      kind: "measurement",
      measurement_key: key,
      label: SPECS[key].label,
      display: SPECS[key].display,
    }),
  ),
  { id: "E7", kind: "key_frame", event: "top", label: "Top frame", frame_index: 170, t_ms: 1400 },
];

const POSE = { kind: "segment", role: "pose", start: { x: 0.5, y: 0.2 }, end: { x: 0.45, y: 0.5 }, style: "solid" } as const;
const ADDRESS_LINE = { kind: "segment", role: "address_line", start: { x: 0.4, y: 0 }, end: { x: 0.4, y: 1 }, style: "dashed" } as const;
const GHOST = { kind: "segment", role: "ghost", start: { x: 0.5, y: 0.2 }, end: { x: 0.4, y: 0.5 }, style: "dashed" } as const;
const ARROW = {
  kind: "arrow",
  role: "dimension",
  start: { x: 0.4, y: 0.5 },
  end: { x: 0.45, y: 0.5 },
  style: "solid",
  label: "7% of body height",
} as const;
const DOWNSWING: KeyFrame["overlay"][number] = {
  kind: "polyline",
  role: "downswing_path",
  points: [
    { x: 0.6, y: 0.2 },
    { x: 0.55, y: 0.4 },
  ],
  style: "dashed",
};

const KEY_FRAMES: KeyFrame[] = [
  { event: "address", image: "keyframes/address.jpg", width: 1080, height: 1920, overlay: [POSE, ADDRESS_LINE] },
  { event: "top", image: "keyframes/top.jpg", width: 1080, height: 1920, overlay: [POSE, DOWNSWING] },
  { event: "impact", image: "keyframes/impact.jpg", width: 1080, height: 1920, overlay: [POSE, ADDRESS_LINE, GHOST, ARROW] },
];

// --------------------------------------------------------------------------- faults

// `lead` and `feel_cue` are the `rules.yaml` texts the engine snapshots into each fault item (Story 4.7).
const FAULT_FOR: Record<string, { label: string; measurement: MeasurementKey; cites: string[]; lead: string; feelCue: string }> = {
  early_extension: {
    label: "Early extension",
    measurement: "hip_toward_ball",
    cites: ["E1", "E2", "E3"],
    lead: "Your hips are moving toward the ball through impact. That's early extension",
    feelCue: "It may feel like you stay down, but at impact your hips have moved toward the ball.",
  },
  loss_of_posture: {
    label: "Loss of posture",
    measurement: "posture_angle_change",
    cites: ["E1", "E2", "E4"],
    lead: "Your head and chest rise out of your posture in the downswing. That's loss of posture",
    feelCue: "It may feel like you keep your posture, but in the downswing your head and chest rise.",
  },
  over_the_top: {
    label: "Over the top",
    measurement: "hand_path_over_top",
    cites: ["E7", "E2", "E5"],
    lead: "Your hands start the downswing out and over the backswing path. That's over the top",
    feelCue: "It may feel like you swing from the inside, but your hands start the downswing out and over.",
  },
};

/** A fault item; `copy: false` leaves out `lead` and `feel_cue`, as on a result stored before Story 4.7. */
function fault(key: string, outcome: FaultItem["outcome"], band: FaultItem["band"], copy = true): FaultItem {
  const f = FAULT_FOR[key];
  const verified = outcome === "verified";
  const link = (role: "cause" | "mechanism" | "fault") => ({ role, label: `${f.label} ${role}`, likely: role === "cause", evidence_ids: f.cites });
  return {
    key,
    label: f.label,
    outcome,
    band,
    deciding_measurement: f.measurement,
    chain: verified ? [link("cause"), link("mechanism"), link("fault")] : [],
    drill: verified ? { name: "Chair drill", dose: "10 reps", instructions: ["Set a chair behind you.", "Keep contact."] } : null,
    mobility: verified
      ? { name: "Hip hinge", dose: "2 × 8", instructions: ["Hinge.", "Return."], notice: "Not medical advice." }
      : null,
    ...(copy ? { lead: f.lead, feel_cue: f.feelCue } : {}),
  };
}

const ABSENT = (key: string): FaultItem => fault(key, "absent", null);

// --------------------------------------------------------------------------- results

const CLIP_CHECKS = (fps: number, fpsOutcome: "pass" | "warn"): AnalysisResult["clip_checks"] => [
  { key: "view", outcome: "pass", display: "Down the line view" },
  { key: "framing", outcome: "pass", display: "Whole body and hands in frame" },
  { key: "fps", outcome: fpsOutcome, display: `${fps} fps` },
  { key: "light", outcome: "pass", display: "Good light, sharp frames" },
  { key: "swing", outcome: "pass", display: "One swing found" },
];

type Options = {
  id: string;
  fps: number;
  bands: Record<MeasurementKey, Band>;
  faults: FaultItem[];
  mainFinding: string;
  observation?: AnalysisResult["observation"];
  fpsWarning?: string | null;
  ruler?: boolean;
  /** The coach's explanation text (Story 4.6: with `[E<n>]` citations); none → `explanation: null`. */
  explanation?: string;
  /** The explanation's source (default `mock`, what the mock adapter writes). */
  explanationSource?: "llm" | "template" | "mock";
  filmBetter?: AnalysisResult["film_better"];
};

function resultView(o: Options): AnalysisView {
  const fpsWarning = o.fpsWarning ?? null;
  const result: AnalysisResult = {
    schema_version: 1,
    clip: { fps: o.fps, duration_ms: 3800, width: 1080, height: 1920, rotation: 0 },
    clip_checks: CLIP_CHECKS(o.fps, fpsWarning ? "warn" : "pass"),
    fps_warning: fpsWarning,
    film_better: o.filmBetter ?? [],
    reasons: [],
    main_finding: o.mainFinding,
    events: [
      { event: "address", frame_index: 52, t_ms: 860, clarity: 0.9 },
      { event: "top", frame_index: 170, t_ms: 1400, clarity: 0.9 },
      { event: "impact", frame_index: 248, t_ms: 2070, clarity: 0.9 },
    ],
    measurements: ORDER.map((key) => measurement(key, o.bands[key], o.ruler ?? true)),
    faults: o.faults,
    observation: o.observation ?? null,
    evidence: FIXTURE_EVIDENCE,
    key_frames: KEY_FRAMES,
    explanation: o.explanation === undefined ? null : { source: o.explanationSource ?? "mock", text: o.explanation },
    step_timings: [],
    rules_hash: "0".repeat(63) + "a",
    pose_backend: "mediapipe",
  };
  return {
    id: o.id,
    status: "result",
    created_at: "2026-12-05T10:00:00Z",
    started_at: "2026-12-05T10:00:01Z",
    finished_at: "2026-12-05T10:00:42Z",
    clip: null,
    progress: { steps: STEPS, partial_evidence: FIXTURE_EVIDENCE, fps: o.fps, fps_warning: fpsWarning },
    fps: o.fps,
    fps_warning: fpsWarning,
    slow: false,
    result,
  };
}

const ALL_HIGH: Record<MeasurementKey, Band> = {
  hip_toward_ball: "high",
  posture_angle_change: "high",
  hand_path_over_top: "medium", // over the top is at most medium
  trail_hip_sway: "low",
};

/** Early extension, verified, high, at 120 fps. */
export const earlyExtension = resultView({
  id: "fx-early",
  fps: 120,
  bands: ALL_HIGH,
  faults: [fault("early_extension", "verified", "high"), ABSENT("loss_of_posture"), ABSENT("over_the_top")],
  mainFinding: "early_extension",
  // The mock explanation's shape (`rules.yaml` mock_explanations.verified_fault), plus an unknown ID.
  explanation:
    "I found Early extension, and I'm sure of it. I measured 7% of body height [E3]. The likely cause is Early extension cause. Practise the Chair drill [E9], and do the Hip hinge to free up the movement.",
});

/** A possible fault (medium): no verified fault, early extension only possible. */
export const possibleFault = resultView({
  id: "fx-possible",
  fps: 120,
  bands: { ...ALL_HIGH, hip_toward_ball: "medium" },
  faults: [fault("early_extension", "possible", "medium"), ABSENT("loss_of_posture"), ABSENT("over_the_top")],
  mainFinding: "no_fault",
});

/** Two verified faults: early extension (high) and loss of posture (medium). */
export const twoVerifiedFaults = resultView({
  id: "fx-two",
  fps: 120,
  bands: { ...ALL_HIGH, posture_angle_change: "medium" },
  faults: [fault("early_extension", "verified", "high"), fault("loss_of_posture", "verified", "medium"), ABSENT("over_the_top")],
  mainFinding: "early_extension",
});

/** No verified fault, with the unverified observation on the posture angle. */
export const noFaultWithObservation = resultView({
  id: "fx-observation",
  fps: 120,
  bands: ALL_HIGH,
  faults: [ABSENT("early_extension"), ABSENT("loss_of_posture"), ABSENT("over_the_top")],
  mainFinding: "no_fault",
  observation: {
    measurement_key: "posture_angle_change",
    template_text: "Your posture angle changed by 6°.",
    text: "Your posture angle changed by 6°.",
    band: "low",
  },
});

/** No verified fault and no observation. */
export const noFaultNoObservation = resultView({
  id: "fx-none",
  fps: 120,
  bands: ALL_HIGH,
  faults: [ABSENT("early_extension"), ABSENT("loss_of_posture"), ABSENT("over_the_top")],
  mainFinding: "no_fault",
  explanation: "No verified fault found in this swing. None of my three rules fired, so I have no drill to give you.",
});

/** Filmed at 60 fps: no band above medium, the fps warning set (its clip check is a `warn`). */
export const sixtyFps = resultView({
  id: "fx-60",
  fps: 60,
  bands: { hip_toward_ball: "medium", posture_angle_change: "medium", hand_path_over_top: "medium", trail_hip_sway: "low" },
  faults: [fault("early_extension", "verified", "medium"), ABSENT("loss_of_posture"), ABSENT("over_the_top")],
  mainFinding: "early_extension",
  fpsWarning: "Filmed at 60 fps — nothing can be rated 'high'.",
});

/** A result stored before Stories 4.5 and 4.7: no `ruler`, no `lead`/`feel_cue`, no film-better copy. */
export const oldResult = resultView({
  id: "fx-old",
  fps: 120,
  bands: ALL_HIGH,
  faults: [fault("early_extension", "verified", "high", false), ABSENT("loss_of_posture"), ABSENT("over_the_top")],
  mainFinding: "early_extension",
  ruler: false,
  explanation: "I found Early extension. I measured 7% of body height [E3].",
  explanationSource: "template",
});

/** Two verified faults, over the top (medium) first in the result: early extension (high) still leads. */
export const twoVerifiedOutOfOrder = resultView({
  id: "fx-two-order",
  fps: 120,
  bands: ALL_HIGH,
  faults: [ABSENT("loss_of_posture"), fault("over_the_top", "verified", "medium"), fault("early_extension", "verified", "high")],
  mainFinding: "early_extension",
});

/** Two verified faults with the same band (medium): the result's order is kept. */
export const twoVerifiedTie = resultView({
  id: "fx-two-tie",
  fps: 120,
  bands: { ...ALL_HIGH, hip_toward_ball: "medium", posture_angle_change: "medium" },
  faults: [fault("loss_of_posture", "verified", "medium"), fault("early_extension", "verified", "medium"), ABSENT("over_the_top")],
  mainFinding: "loss_of_posture",
});

/** Early extension verified with a low band, a film-better hint from `rules.reasons.low_visibility`. */
export const lowBand = resultView({
  id: "fx-low",
  fps: 120,
  bands: { ...ALL_HIGH, hip_toward_ball: "low" },
  faults: [fault("early_extension", "verified", "low"), ABSENT("loss_of_posture"), ABSENT("over_the_top")],
  mainFinding: "early_extension",
  filmBetter: [
    {
      code: "low_visibility",
      guide_step: "framing",
      label: "Body hard to see",
      detail: "Parts of your body were hard to see, so I'm less sure.",
    },
  ],
});

/** Early extension verified, its mobility exercise without `notice` (a malformed or very old result, Story 4.8). */
export const mobilityNoNotice = resultView({
  id: "fx-no-notice",
  fps: 120,
  bands: ALL_HIGH,
  faults: [
    { ...fault("early_extension", "verified", "high"), mobility: { name: "Hip hinge", dose: "2 × 8", instructions: ["Hinge."], notice: null } },
    ABSENT("loss_of_posture"),
    ABSENT("over_the_top"),
  ],
  mainFinding: "early_extension",
});

/** Early extension verified, loss of posture possible (medium), over the top absent, a sway observation (Story 4.9). */
export const verifiedWithPossibleAndObservation = resultView({
  id: "fx-possible-observation",
  fps: 120,
  bands: { ...ALL_HIGH, posture_angle_change: "medium" },
  faults: [fault("early_extension", "verified", "high"), fault("loss_of_posture", "possible", "medium"), ABSENT("over_the_top")],
  mainFinding: "early_extension",
  observation: {
    measurement_key: "trail_hip_sway",
    template_text: "Your trail hip moved 4° away from the target in the backswing.",
    text: "Your trail hip moved 4° away from the target in the backswing.",
    band: "low",
  },
});

export const RESULT_FIXTURES = {
  earlyExtension,
  possibleFault,
  twoVerifiedFaults,
  noFaultWithObservation,
  noFaultNoObservation,
  sixtyFps,
  oldResult,
  twoVerifiedOutOfOrder,
  twoVerifiedTie,
  lowBand,
  mobilityNoNotice,
  verifiedWithPossibleAndObservation,
} as const;
