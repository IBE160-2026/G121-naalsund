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
  confidence: (level: ConfidenceLevel) => `confidence: ${level}`,
} as const;
