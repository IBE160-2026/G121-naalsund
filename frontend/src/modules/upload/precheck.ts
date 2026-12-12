// Advisory client pre-checks before an upload (UX-DR31). The server decides everything else, in
// its own order; these only spare the player a pointless upload. Limits always come from config.
import type { UploadLimits } from "@/shared/api";

export type ClipFacts = {
  name: string;
  /** Bytes. */
  size: number;
  /** The browser-read length in seconds; null when the browser could not read it. */
  durationS: number | null;
};

export type Refusal =
  | { kind: "format" }
  /** `seconds`: the browser-read length. */
  | { kind: "too_long"; seconds: number }
  | { kind: "too_large" };

/** "SWING.MOV" → "mov"; no extension → "". */
export function extensionOf(name: string): string {
  const dot = name.lastIndexOf(".");
  return dot <= 0 || dot === name.length - 1 ? "" : name.slice(dot + 1).toLowerCase();
}

/** True when the browser read a usable length. */
export function isKnownLength(durationS: number | null): durationS is number {
  return durationS !== null && Number.isFinite(durationS) && durationS > 0;
}

/**
 * In order: extension (case-insensitive) → length (an unknown length passes) → size (decimal MB).
 * Returns the first refusal, or null when the clip may be sent.
 */
export function precheckClip(clip: ClipFacts, limits: UploadLimits): Refusal | null {
  const formats = limits.formats.map((f) => f.toLowerCase());
  if (!formats.includes(extensionOf(clip.name))) return { kind: "format" };
  if (isKnownLength(clip.durationS) && clip.durationS > limits.max_clip_seconds) {
    return { kind: "too_long", seconds: clip.durationS };
  }
  if (clip.size > limits.max_upload_mb * 1_000_000) return { kind: "too_large" };
  return null;
}
