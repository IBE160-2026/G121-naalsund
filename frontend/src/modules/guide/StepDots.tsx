import { cn } from "@/lib/utils";

type StepDotsProps = {
  /** 1-based current step. */
  current: number;
  total: number;
  className?: string;
};

/** Six 8px step dots, the current one clay, the others hairline (UX-DR37). Decorative: the visible
 * "Step n of 6" label already states the progress, so the dots are hidden from screen readers. */
export function StepDots({ current, total, className }: StepDotsProps) {
  return (
    <div
      aria-hidden="true"
      data-slot="step-dots"
      className={cn("flex items-center justify-center gap-2", className)}
    >
      {Array.from({ length: total }, (_, i) => (
        <span
          key={i}
          aria-hidden="true"
          data-current={i + 1 === current ? "true" : undefined}
          className={cn("size-2 rounded-full", i + 1 === current ? "bg-clay" : "bg-hairline")}
        />
      ))}
    </div>
  );
}
