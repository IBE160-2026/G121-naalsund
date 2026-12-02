import { cn } from "@/lib/utils";

/**
 * A teal evidence pin with its number (DESIGN.md Evidence pin). On the landing it is a picture of a
 * pin: plain text, never a control.
 */
export function Pin({ n, className }: { n: number; className?: string }) {
  return (
    <span
      data-slot="pin"
      className={cn(
        "inline-flex size-[18px] shrink-0 items-center justify-center rounded-pin bg-evidence-teal type-pin text-on-evidence",
        className,
      )}
    >
      {n}
    </span>
  );
}
