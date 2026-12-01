import { cn } from "@/lib/utils";

type CoachMarkProps = {
  /** Rendered width and height in px. 28 on its own (coach messages), 26 inside the wordmark. */
  size?: number;
  className?: string;
};

/**
 * The coach mark: a clay circle with a paper flag on a short pin and a curved ground stroke
 * (geometry from mockups/02-upload.svg). Decorative, so always hidden from assistive tech.
 */
export function CoachMark({ size = 28, className }: CoachMarkProps) {
  return (
    <svg
      viewBox="0 0 26.4 26.4"
      width={size}
      height={size}
      aria-hidden="true"
      focusable="false"
      className={cn("shrink-0", className)}
    >
      <circle cx="13.2" cy="13.2" r="13.2" className="fill-clay" />
      <path
        d="M9.9 19.8 L9.9 5.94 L19.14 9.24 L9.9 12.54"
        className="fill-on-clay stroke-on-clay"
        strokeWidth={1.58}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M5.28 20.06 Q13.2 17.16 21.12 20.06"
        className="fill-none stroke-on-clay"
        strokeWidth={1.32}
        strokeLinecap="round"
      />
    </svg>
  );
}
