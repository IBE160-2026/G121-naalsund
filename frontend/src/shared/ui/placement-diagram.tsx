// The top-down placement diagram (UX-DR37; mockups/05-other-pages.svg, step frame): on every guide
// step and in the Evidence panel before upload (Story 3.7). Token classes only; teal only on
// the distance text (measured-value colour rule). A `viewBox` and no fixed width: it scales to the
// column, so it never scrolls a 360px phone sideways.
import { cn } from "@/lib/utils";

export const PLACEMENT_DIAGRAM_COPY = {
  label: "Top-down placement: phone 2.4–3.7 m (8–12 ft) behind the player, at hand height, on the target line",
  target: "target",
  phone: "phone",
  you: "you",
  distance: "2.4–3.7 m · 8–12 ft",
} as const;

const COPY = PLACEMENT_DIAGRAM_COPY;

type PlacementDiagramProps = { className?: string };

export function PlacementDiagram({ className }: PlacementDiagramProps) {
  return (
    <svg
      viewBox="0 28 350 180"
      role="img"
      aria-label={COPY.label}
      focusable="false"
      data-slot="placement-diagram"
      className={cn("block h-auto w-full", className)}
    >
      {/* Dashed target line with its arrow head and label. */}
      <line x1={24} y1={66} x2={326} y2={66} strokeWidth={1.2} strokeDasharray="5 4" className="stroke-ink-2" />
      <path
        d="M318 61 L326 66 L318 71"
        strokeWidth={1.2}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="fill-none stroke-ink-2"
      />
      <text x={326} y={52} textAnchor="end" className="type-meta fill-ink-2">
        {COPY.target}
      </text>
      {/* The player from above (ghost-body shoulders, ink-2 head) and the ball on the target line. */}
      <ellipse cx={236} cy={104} rx={28} ry={15} className="fill-ghost-body" />
      <circle cx={236} cy={104} r={9} className="fill-ink-2" />
      <circle cx={236} cy={66} r={4} strokeWidth={1.2} className="fill-card stroke-ink-2" />
      {/* The phone block behind the player, on the line of the hands. */}
      <rect x={50} y={90} width={15} height={28} rx={3} ry={3} className="fill-ink" />
      <line x1={70} y1={104} x2={206} y2={104} strokeWidth={1.2} strokeDasharray="3 3" className="stroke-hairline" />
      <text x={57} y={142} textAnchor="middle" className="type-meta fill-ink-2">
        {COPY.phone}
      </text>
      <text x={236} y={142} textAnchor="middle" className="type-meta fill-ink-2">
        {COPY.you}
      </text>
      {/* The distance, phone to player. */}
      <line x1={57} y1={170} x2={236} y2={170} strokeWidth={1.4} className="stroke-ink-2" />
      <line x1={57} y1={164} x2={57} y2={176} strokeWidth={1.4} className="stroke-ink-2" />
      <line x1={236} y1={164} x2={236} y2={176} strokeWidth={1.4} className="stroke-ink-2" />
      <text x={146} y={194} textAnchor="middle" className="type-mono-meta font-semibold fill-evidence-teal">
        {COPY.distance}
      </text>
    </svg>
  );
}
