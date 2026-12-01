import { cn } from "@/lib/utils";

import { CoachMark } from "./CoachMark";

/** The mark is 26px inside the wordmark at both sizes (DESIGN.md coach-mark.size-wordmark). */
export const WORDMARK_MARK_SIZE = 26;

const SIZE_CLASS = {
  rail: "type-wordmark",
  signin: "type-wordmark-large",
} as const;

type WordmarkProps = {
  /** `rail` = 24px (app rail), `signin` = 34px (sign in, placeholder home). */
  size?: keyof typeof SIZE_CLASS;
  className?: string;
};

/** Coach mark + "AI" in clay italic + "coach" in ink. Its accessible name is "AIcoach". */
export function Wordmark({ size = "rail", className }: WordmarkProps) {
  return (
    <span
      data-size={size}
      className={cn("inline-flex items-center gap-1.5 leading-none", SIZE_CLASS[size], className)}
    >
      <CoachMark size={WORDMARK_MARK_SIZE} />
      <span>
        <span className="text-clay italic">AI</span>
        <span className="text-ink">coach</span>
      </span>
    </span>
  );
}
