import { cn } from "@/lib/utils";

/** The radius tokens in px (globals.css `--radius-*`; a test keeps them equal). */
export const RADIUS_PX = {
  bar: 1,
  pin: 4,
  thumb: 6,
  frame: 10,
  sm: 12,
  md: 14,
  lg: 18,
  device: 44,
  full: 9999,
} as const;

const STROKE_PX = 1.4;
const DASH = "5 4";

/** The px radius of the last `rounded-<token>` class (the default is `rounded-frame`). */
function radiusOf(classes: string): number {
  let radius: number = RADIUS_PX.frame;
  for (const name of classes.split(/\s+/)) {
    const match = /^rounded-(\w+)$/.exec(name);
    if (match && match[1] in RADIUS_PX) radius = RADIUS_PX[match[1] as keyof typeof RADIUS_PX];
  }
  return radius;
}

type PlaceholderProps = {
  /** Centred meta label; without one the box is decorative (hidden from assistive tech). */
  label?: string;
  /** Give it the final layout's size, so nothing jumps when the content arrives. */
  className?: string;
};

/**
 * Dashed placeholder in the final layout: "not yet there" (DESIGN.md Shapes, UX-DR45). Never a
 * spinner. Paper fill with a 1.4px dashed hairline stroke, dash pattern 5 4: drawn as an SVG rect
 * over the box, because a CSS `dashed` border cannot set the pattern. The rect follows the box's
 * radius token.
 */
export function Placeholder({ label, className }: PlaceholderProps) {
  const classes = cn(
    "relative flex items-center justify-center rounded-frame bg-paper px-4 text-center type-meta text-ink-2",
    className,
  );
  // The stroke is centred on the rect's edge, so the rect is inset by half the stroke.
  const rx = Math.max(radiusOf(classes) - STROKE_PX / 2, 0);
  return (
    <div data-slot="placeholder" aria-hidden={label ? undefined : true} className={classes}>
      <svg
        data-slot="placeholder-outline"
        aria-hidden="true"
        focusable="false"
        className="pointer-events-none absolute top-[0.7px] left-[0.7px] size-[calc(100%-1.4px)] overflow-visible"
      >
        <rect
          width="100%"
          height="100%"
          rx={rx}
          ry={rx}
          className="fill-none stroke-hairline"
          strokeWidth={STROKE_PX}
          strokeDasharray={DASH}
        />
      </svg>
      {label ? <span className="relative">{label}</span> : null}
    </div>
  );
}
