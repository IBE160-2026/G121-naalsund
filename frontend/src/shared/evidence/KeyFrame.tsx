"use client";

import type { ReactNode } from "react";

import { cn } from "@/lib/utils";
import type { OverlayItem } from "@/shared/api";

import { BOX_HEIGHT, BOX_WIDTH, type FitRect, fitRect, toBox } from "./frameGeometry";

type Pt = { x: number; y: number };
type OverlayOf<K extends OverlayItem["kind"]> = Extract<OverlayItem, { kind: K }>;

// Stroke widths are in viewBox units (322×360), so they scale with the box (DESIGN.md `key-frame`).
const CAPSULE_WIDTH = 21;
const SKELETON_WIDTH = 3.4;
const DOT_R = 5.6;
const DOT_STROKE = 2.6;
const RING_R = 13;
const RING_STROKE = 2;
const HIP_DOT_R = 6.5;
const REFERENCE_WIDTH = 2.4;
const ARROW_WIDTH = 3;
const ARROW_HEAD = 9;
const ARROW_HALF = 8;
const ARROW_TICK = 12;
const LABEL_SIZE = 17;

const segmentsPath = (segments: readonly { start: Pt; end: Pt }[]) =>
  segments.map(({ start, end }) => `M${r(start.x)} ${r(start.y)} L${r(end.x)} ${r(end.y)}`).join(" ");
const polylinePath = (points: readonly Pt[]) =>
  points.map((p, i) => `${i === 0 ? "M" : "L"}${r(p.x)} ${r(p.y)}`).join(" ");
const r = (n: number) => Math.round(n * 100) / 100;

/** The dimension arrow: shaft, a tick at the start (the address line), a head at the end, its label. */
function Arrow({ start, end, label }: { start: Pt; end: Pt; label?: string | null }) {
  const dx = end.x - start.x;
  const dy = end.y - start.y;
  const length = Math.hypot(dx, dy);
  const ux = length > 0 ? dx / length : 1;
  const uy = length > 0 ? dy / length : 0;
  const nx = -uy;
  const ny = ux;
  const head =
    length > 0
      ? `M${r(end.x - ARROW_HEAD * ux + ARROW_HALF * nx)} ${r(end.y - ARROW_HEAD * uy + ARROW_HALF * ny)} ` +
        `L${r(end.x)} ${r(end.y)} ` +
        `L${r(end.x - ARROW_HEAD * ux - ARROW_HALF * nx)} ${r(end.y - ARROW_HEAD * uy - ARROW_HALF * ny)}`
      : null;
  const midX = Math.min(BOX_WIDTH - 40, Math.max(40, (start.x + end.x) / 2));
  const labelY = Math.max(LABEL_SIZE + 4, Math.min(start.y, end.y) - ARROW_TICK - 6);
  return (
    <g data-overlay="dimension">
      <line
        x1={r(start.x)}
        y1={r(start.y)}
        x2={r(end.x)}
        y2={r(end.y)}
        strokeWidth={ARROW_WIDTH}
        strokeLinecap="round"
        className="stroke-body-line"
      />
      <line
        x1={r(start.x - ARROW_TICK * nx)}
        y1={r(start.y - ARROW_TICK * ny)}
        x2={r(start.x + ARROW_TICK * nx)}
        y2={r(start.y + ARROW_TICK * ny)}
        strokeWidth={ARROW_WIDTH}
        strokeLinecap="round"
        className="stroke-body-line"
      />
      {head ? (
        <path
          d={head}
          strokeWidth={ARROW_WIDTH}
          strokeLinecap="round"
          strokeLinejoin="round"
          className="fill-none stroke-body-line"
        />
      ) : null}
      {label ? (
        <text
          data-overlay="dimension-label"
          x={r(midX)}
          y={r(labelY)}
          textAnchor="middle"
          fontSize={LABEL_SIZE}
          fontWeight={600}
          // A ground-coloured halo under the glyphs keeps the label legible on a bright photo.
          stroke="currentColor"
          strokeWidth={5}
          strokeLinejoin="round"
          paintOrder="stroke"
          className="fill-body-line font-mono text-keyframe-ground"
        >
          {label}
        </text>
      ) : null}
    </g>
  );
}

/**
 * The overlay drawn over the frame in DESIGN.md key-frame tokens: ghost-body capsules along the
 * measured pose segments under the body-line skeleton, the dashed address line and address pose,
 * the hand paths, keypoint dots, the ringed hip and the dimension arrow with the result's label.
 * Unknown roles or kinds are skipped. No graph paper, axes or ticks; never teal.
 */
export function KeyFrameOverlay({ overlay, fit }: { overlay: readonly OverlayItem[]; fit: FitRect }) {
  const at = (p: Pt) => toBox(fit, p);
  const segments = (role: OverlayItem["role"]) =>
    overlay
      .filter((i): i is OverlayOf<"segment"> => i.kind === "segment" && i.role === role)
      .map((i) => ({ start: at(i.start), end: at(i.end) }));
  const pose = segments("pose");
  const ghost = segments("ghost");
  const addressLines = segments("address_line");
  const polylines = overlay.filter(
    (i): i is OverlayOf<"polyline"> =>
      i.kind === "polyline" && (i.role === "backswing_path" || i.role === "downswing_path") && i.points.length >= 2,
  );
  const points = overlay.filter((i): i is OverlayOf<"point"> => i.kind === "point");
  const dots = points.filter((p) => p.role === "pose" || (p.role === "hip" && !p.ring));
  const hips = points.filter((p) => p.role === "hip" && p.ring);
  const arrows = overlay.filter((i): i is OverlayOf<"arrow"> => i.kind === "arrow" && i.role === "dimension");

  return (
    <svg
      viewBox={`0 0 ${BOX_WIDTH} ${BOX_HEIGHT}`}
      aria-hidden="true"
      focusable="false"
      data-slot="key-frame-overlay"
      className="absolute inset-0 size-full"
    >
      {pose.map(({ start, end }, i) => (
        <line
          key={`capsule-${i}`}
          data-overlay="capsule"
          x1={r(start.x)}
          y1={r(start.y)}
          x2={r(end.x)}
          y2={r(end.y)}
          strokeWidth={CAPSULE_WIDTH}
          strokeLinecap="round"
          className="stroke-ghost-body opacity-[.17]"
        />
      ))}
      {addressLines.length > 0 ? (
        <path
          data-overlay="address_line"
          d={segmentsPath(addressLines)}
          strokeWidth={REFERENCE_WIDTH}
          strokeDasharray="9 7"
          className="fill-none stroke-paper opacity-75"
        />
      ) : null}
      {ghost.length > 0 ? (
        <path
          data-overlay="ghost"
          d={segmentsPath(ghost)}
          strokeWidth={REFERENCE_WIDTH}
          strokeDasharray="7 6"
          strokeLinecap="round"
          className="fill-none stroke-body-line opacity-40"
        />
      ) : null}
      {pose.length > 0 ? (
        <path
          data-overlay="skeleton"
          d={segmentsPath(pose)}
          strokeWidth={SKELETON_WIDTH}
          strokeLinecap="round"
          strokeLinejoin="round"
          className="fill-none stroke-body-line"
        />
      ) : null}
      {polylines.map((line, i) => (
        <path
          key={`path-${i}`}
          data-overlay={line.role}
          d={polylinePath(line.points.map(at))}
          strokeWidth={REFERENCE_WIDTH}
          strokeDasharray={line.role === "downswing_path" ? "7 6" : undefined}
          strokeLinecap="round"
          strokeLinejoin="round"
          className="fill-none stroke-body-line"
        />
      ))}
      {dots.map((p, i) => {
        const c = at(p.at);
        return (
          <circle
            key={`dot-${i}`}
            data-overlay="dot"
            cx={r(c.x)}
            cy={r(c.y)}
            r={DOT_R}
            strokeWidth={DOT_STROKE}
            className="fill-keyframe-ground stroke-body-line"
          />
        );
      })}
      {hips.map((p, i) => {
        const c = at(p.at);
        return (
          <g key={`hip-${i}`} data-overlay="hip">
            <circle
              cx={r(c.x)}
              cy={r(c.y)}
              r={RING_R}
              strokeWidth={RING_STROKE}
              className="fill-none stroke-body-line opacity-80"
            />
            <circle cx={r(c.x)} cy={r(c.y)} r={HIP_DOT_R} className="fill-body-line" />
          </g>
        );
      })}
      {arrows.map((a, i) => (
        <Arrow key={`arrow-${i}`} start={at(a.start)} end={at(a.end)} label={a.label} />
      ))}
    </svg>
  );
}

export type KeyFrameProps = {
  /** The JPEG URL (`/api/analyses/{id}/keyframes/{event}`). */
  src: string;
  /** The upright frame size the overlay was normalised to. */
  width: number;
  height: number;
  overlay: readonly OverlayItem[];
  /** The frame name, e.g. "Impact frame". */
  name: string;
  /** The caption time, e.g. "2.07 s"; none → no time. */
  time?: string;
  alt: string;
  /** The `<img>` failed to load (the caller may fall back to a placeholder). */
  onError?: () => void;
  /** Classes for the frame box (the 3px cited outline). */
  boxClassName?: string;
  /** An id for the `<img>` (an opener button can be described by its alt text). */
  imgId?: string;
  /** Drawn inside the box over the frame (the pin in the corner). */
  children?: ReactNode;
  className?: string;
};

/**
 * A key frame (DESIGN.md Key frame, UX-DR15): the full upright JPEG letterboxed in a 322:360 box on
 * key-frame ground (never cropped), the SVG overlay mapped onto the image, and the caption: the name
 * in frame-label and the event time in mono meta. No spinner while the JPEG loads; the ground shows.
 */
export function KeyFrame({
  src,
  width,
  height,
  overlay,
  name,
  time,
  alt,
  onError,
  boxClassName,
  imgId,
  children,
  className,
}: KeyFrameProps) {
  const fit = fitRect(width, height);
  return (
    <figure data-slot="key-frame" className={cn("m-0 flex w-full flex-col gap-2", className)}>
      <div
        data-slot="key-frame-box"
        className={cn("relative aspect-[322/360] w-full overflow-hidden rounded-frame bg-keyframe-ground", boxClassName)}
      >
        {/* eslint-disable-next-line @next/next/no-img-element -- a cookie-authenticated API image, never optimised */}
        <img
          id={imgId}
          src={src}
          alt={alt}
          width={width}
          height={height}
          decoding="async"
          draggable={false}
          onError={onError}
          className="absolute inset-0 size-full object-contain"
        />
        <KeyFrameOverlay overlay={overlay} fit={fit} />
        {children}
      </div>
      <figcaption data-slot="key-frame-caption" className="flex flex-wrap items-baseline justify-between gap-x-2">
        <span className="type-frame-label text-ink">{name}</span>
        {time ? <span className="type-mono-meta text-ink-2">{time}</span> : null}
      </figcaption>
    </figure>
  );
}
