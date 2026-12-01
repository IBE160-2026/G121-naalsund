import { cn } from "@/lib/utils";

type PlaceholderProps = {
  /** Centred meta label; without one the box is decorative (hidden from assistive tech). */
  label?: string;
  /** Give it the final layout's size, so nothing jumps when the content arrives. */
  className?: string;
};

/** Dashed placeholder in the final layout: "not yet there" (DESIGN.md Shapes). Never a spinner. */
export function Placeholder({ label, className }: PlaceholderProps) {
  return (
    <div
      data-slot="placeholder"
      aria-hidden={label ? undefined : true}
      className={cn(
        "flex items-center justify-center rounded-frame border-[1.4px] border-dashed border-ink-2 bg-paper px-4 text-center type-meta text-ink-2",
        className,
      )}
    >
      {label ? <span>{label}</span> : null}
    </div>
  );
}
