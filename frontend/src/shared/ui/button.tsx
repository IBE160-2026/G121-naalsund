"use client";

import { Button as ButtonPrimitive } from "@base-ui/react/button";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

// Usage: one clay primary per screen; later page stories assert it.
// primary = the one main action; secondary = card with an ink border; dark = "New swing" and
// destructive confirmations inside a sheet (DESIGN.md Buttons).
const buttonVariants = cva(
  "inline-flex shrink-0 cursor-pointer items-center justify-center gap-2 rounded-full px-6 whitespace-nowrap select-none type-button transition-colors disabled:cursor-not-allowed",
  {
    variants: {
      variant: {
        primary: "h-14 md:h-13",
        secondary: "h-13 border-[1.4px] border-ink bg-card text-ink",
        dark: "h-11 bg-ink text-ink-on-dark",
      },
      disabled: {
        true: "",
        false: "",
      },
    },
    compoundVariants: [
      { variant: "primary", disabled: false, className: "bg-clay text-on-clay" },
      { variant: "primary", disabled: true, className: "bg-paper-2 text-ink-2" },
    ],
    defaultVariants: { variant: "primary", disabled: false },
  },
);

type ButtonProps = Omit<ButtonPrimitive.Props, "className"> &
  Omit<VariantProps<typeof buttonVariants>, "disabled"> & {
    className?: string;
  };

function Button({ className, variant = "primary", type = "button", disabled = false, ...props }: ButtonProps) {
  return (
    <ButtonPrimitive
      data-slot="button"
      data-variant={variant}
      type={type}
      disabled={disabled}
      className={cn(buttonVariants({ variant, disabled }), className)}
      {...props}
    />
  );
}

export { Button, buttonVariants };
export type { ButtonProps };
