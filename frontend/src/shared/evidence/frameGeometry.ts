// Pure helpers for the key frame (Story 4.4): the 322:360 box, the fit of the upright JPEG inside it,
// the caption time and the alt text. Overlay geometry is normalised data from `AnalysisResult`; the
// frontend only maps it into the box and never invents a point.
import type { OverlayItem } from "@/shared/api";

import { KEY_FRAME_COPY as COPY } from "./copy";

/** The key frame box (DESIGN.md `key-frame` aspect 322 / 360), also the overlay's viewBox. */
export const BOX_WIDTH = 322;
export const BOX_HEIGHT = 360;

export type FitRect = { x: number; y: number; width: number; height: number };

/**
 * Where a `width`×`height` image lands in the box when scaled to fit (`object-contain`): scale
 * `s = min(322/width, 360/height)`, centred. Never cropped. A missing size fills the box.
 */
export function fitRect(width: number, height: number): FitRect {
  if (!(width > 0) || !(height > 0)) return { x: 0, y: 0, width: BOX_WIDTH, height: BOX_HEIGHT };
  const s = Math.min(BOX_WIDTH / width, BOX_HEIGHT / height);
  const w = width * s;
  const h = height * s;
  return { x: (BOX_WIDTH - w) / 2, y: (BOX_HEIGHT - h) / 2, width: w, height: h };
}

/** A normalised point in box units: `ox + x·w, oy + y·h`. */
export function toBox(fit: FitRect, p: { x: number; y: number }): { x: number; y: number } {
  return { x: fit.x + p.x * fit.width, y: fit.y + p.y * fit.height };
}

/** The caption time: 2070 → "2.07 s"; no `t_ms` → undefined (no time shown). */
export function frameTime(tMs: number | null | undefined): string | undefined {
  return typeof tMs === "number" && Number.isFinite(tMs) ? COPY.time(tMs) : undefined;
}

const capitalise = (text: string) => (text ? text.charAt(0).toUpperCase() + text.slice(1) : text);

/** What the overlay shows, from the roles present: "Body lines, hip ringed, …" (no full stop). */
function overlayParts(overlay: readonly OverlayItem[]): string[] {
  const has = (kind: OverlayItem["kind"], role: OverlayItem["role"]) =>
    overlay.some((item) => item.kind === kind && item.role === role);
  const parts: string[] = [];
  if (has("segment", "pose") || has("point", "pose")) parts.push(COPY.parts.pose);
  if (overlay.some((item) => item.kind === "point" && item.role === "hip" && item.ring)) parts.push(COPY.parts.hip);
  if (has("segment", "address_line")) parts.push(COPY.parts.addressLine);
  if (has("segment", "ghost")) parts.push(COPY.parts.ghost);
  const path: string[] = [];
  if (has("polyline", "backswing_path")) path.push(COPY.parts.backswing);
  if (has("polyline", "downswing_path")) path.push(COPY.parts.downswing);
  if (path.length > 0) parts.push(`${COPY.parts.handPath}: ${path.join(", ")}`);
  return parts;
}

/** The dimension arrow's label (the result's `display`), if the overlay has one. */
export function arrowLabel(overlay: readonly OverlayItem[]): string | undefined {
  for (const item of overlay) {
    if (item.kind === "arrow" && item.role === "dimension" && item.label) return item.label;
  }
  return undefined;
}

type AltInput = {
  /** The frame name, e.g. "Impact frame". */
  name: string;
  /** The caption time, e.g. "2.07 s". */
  time?: string;
  overlay: readonly OverlayItem[];
  /** The label of the measurement the arrow shows (its deciding measurement). */
  measurementLabel?: string;
};

/**
 * The key frame's alt text: "{name}, {time}. {what the overlay shows}." and, with a dimension
 * arrow, "{measurement label}: {arrow label}, measured from the dashed address line."
 */
export function keyFrameAlt({ name, time, overlay, measurementLabel }: AltInput): string {
  const sentences = [time ? `${name}, ${time}.` : `${name}.`];
  const parts = overlayParts(overlay);
  if (parts.length > 0) sentences.push(`${capitalise(parts.join(", "))}.`);
  const arrow = arrowLabel(overlay);
  if (arrow) sentences.push(COPY.measured(measurementLabel, arrow));
  return sentences.join(" ");
}
