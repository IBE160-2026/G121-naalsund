// Evidence panel, drawer, tray, chip and confidence band copy (UX-DR10–UX-DR14). Approved as written (D1).
export type ConfidenceLevel = "high" | "medium" | "low";

export const EVIDENCE_PANEL_COPY = {
  title: "Evidence",
  chip: (n: number) => `Evidence · ${n}`,
  trayTitle: "Evidence · pinned live",
  diagramTitle: "Where to put the phone",
  close: "Close evidence",
  open: "Open evidence",
  pin: (n: number, label: string) => `Evidence ${n}, ${label}`,
  /** A measurement pin or citation (Story 4.6): "Evidence 3, hip movement toward the ball, 7% of
   * body height, confidence high". `label` comes lower-cased (first letter). */
  measurementPin: (n: number, label: string, display: string, band: ConfidenceLevel) =>
    `Evidence ${n}, ${label}, ${display}, confidence ${band}`,
  /** A key frame pin or citation (Story 4.6): "Evidence 1, address frame, 0.84 s". */
  framePin: (n: number, label: string, time: string) => `Evidence ${n}, ${label}, ${time}`,
  confidence: (level: ConfidenceLevel) => `confidence: ${level}`,
  /** The header count on a result: "3 pins", "1 pin". */
  pins: (n: number) => (n === 1 ? "1 pin" : `${n} pins`),
} as const;

// The result section of the Evidence panel (Story 4.5; DESIGN.md Evidence panel, Threshold ruler,
// Disclosure rows). Every number in it is an engine `display`; only words live here.
export const MEASUREMENT_COPY = {
  /** The rule tick's label: "rule 9%". */
  rule: (display: string) => `rule ${display}`,
  /** For screen readers, after the value (the ruler itself is decorative). */
  ruleSentence: (display: string) => `Rule: ${display}.`,
  more: (k: number) => (k === 1 ? "1 more measurement" : `${k} more measurements`),
  /** The collapsed line: the other measurements' labels, lower-cased, joined. */
  moreLine: (labels: readonly string[]) => labels.map((l) => l.toLowerCase()).join(" · "),
  clipChecks: "Clip checks passed",
  clipCount: (passed: number, total: number) => `${passed} of ${total}`,
  clipChecksName: (passed: number, total: number) => `Clip checks passed · ${passed} of ${total}`,
  /** The dashed-line legend, per dashed overlay role in the lead frames. */
  legend: {
    address_line: "your hips at address",
    ghost: "your address pose",
    downswing_path: "downswing hand path",
  },
} as const;

// Key frame caption and alt text (Story 4.4; DESIGN.md Key frame). Only the event time is formatted
// here (two decimals, D1); every measured number comes verbatim from the result's `display`.
export const KEY_FRAME_COPY = {
  /** The event time under a frame: 2070 ms → "2.07 s". */
  time: (tMs: number) => `${(tMs / 1000).toFixed(2)} s`,
  /** What each overlay role shows, in drawing-description order. */
  parts: {
    pose: "body lines",
    hip: "hip ringed",
    addressLine: "dashed line through the address hip",
    ghost: "address pose dashed",
    handPath: "hand path",
    backswing: "backswing solid",
    downswing: "downswing dashed",
  },
  /** The dimension arrow: "{measurement}: {display}, measured from the dashed address line." */
  measured: (label: string | undefined, display: string) =>
    label ? `${label}: ${display}, measured from the dashed address line.` : `${display}, measured from the dashed address line.`,
} as const;
