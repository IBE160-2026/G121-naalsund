"use client";

import { Button as ButtonPrimitive } from "@base-ui/react/button";
import type { VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

import { buttonVariants } from "./button-variants";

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
