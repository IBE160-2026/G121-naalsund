// "Film down the line": a top-down sketch of where the phone stands (mockups/01-landing.svg).
// Solid lines only: dashes mean "inferred" on this site, and teal means measured.
import { HOW_IT_WORKS_COPY } from "../copy";

const COPY = HOW_IT_WORKS_COPY.camera;

export function CameraDistance() {
  return (
    <svg
      viewBox="0 0 368 138"
      role="img"
      aria-label={COPY.label}
      focusable="false"
      data-slot="camera-distance"
      className="block h-full max-h-[138px] w-full"
    >
      {/* Target line with its arrow head. */}
      <line x1={24} y1={50} x2={340} y2={50} strokeWidth={1.2} className="stroke-ink-2" />
      <path
        d="M332 45 L340 50 L332 55"
        strokeWidth={1.2}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="fill-none stroke-ink-2"
      />
      <text x={340} y={38} textAnchor="end" className="type-meta fill-ink-2">
        {COPY.target}
      </text>
      {/* Player from above (ghost-body shoulders, ink-2 head) and the ball on the target line. */}
      <ellipse cx={234} cy={82} rx={24} ry={13} className="fill-ghost-body" />
      <circle cx={234} cy={82} r={8} className="fill-ink-2" />
      <circle cx={234} cy={50} r={3.5} strokeWidth={1.2} className="fill-card stroke-ink-2" />
      {/* The phone, then the distance from phone to player. */}
      <rect x={76} y={69} width={13} height={25} rx={3} ry={3} className="fill-ink" />
      <line x1={96} y1={81} x2={204} y2={81} strokeWidth={1.2} className="stroke-ink-2" />
      <line x1={96} y1={75} x2={96} y2={87} strokeWidth={1.2} className="stroke-ink-2" />
      <line x1={204} y1={75} x2={204} y2={87} strokeWidth={1.2} className="stroke-ink-2" />
      <text x={150} y={112} textAnchor="middle" className="type-mono-meta fill-ink-2">
        {COPY.distance}
      </text>
    </svg>
  );
}
