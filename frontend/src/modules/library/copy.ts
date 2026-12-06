// Swing library copy (UX-DR38, UX-DR45, EXPERIENCE.md). Approved as written (D1). Never "Saved".

/** "1 swing" / "n swings". */
export function swingsLabel(count: number): string {
  return count === 1 ? "1 swing" : `${count} swings`;
}

export const LIBRARY_COPY = {
  title: "Swing library",
  /** The header meta: "5 swings · only you can see them". */
  meta: (count: number) => `${swingsLabel(count)} · only you can see them`,
  empty: "No swings yet. Every clip you send lands here.",
  newSwing: "New swing",
  analysing: "Analysing…",
  cannotAnalyse: "Cannot analyse",
  notAnalysed: "Not analysed",
  analysisDeleted: "Analysis deleted",
  clipDeleted: "clip deleted",
  preparingPlayback: "Preparing playback…",
  noThumbnail: "No thumbnail",
  /** The clip-deleted row title: "11 Nov 2026 · Early extension". */
  clipDeletedTitle: (date: string, label: string | null) => (label ? `${date} · ${label}` : date),
  /** The rail's recent-swings heading (Story 5.3). */
  swings: "Swings",
  /** A rail row's title for a swing sent today (local calendar day). */
  today: "today",
  /** The clip detail (Story 5.4). */
  openAnalysis: "Open analysis",
  playbackFailed: "This clip can't be played back.",
  browserCannotPlay: "This clip can't play in this browser.",
} as const;
