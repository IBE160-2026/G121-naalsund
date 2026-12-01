"use client";

import { useId, type ComponentProps, type ReactNode } from "react";

import { cn } from "@/lib/utils";

import { joinIds } from "./describedby";
import { InlineMessage } from "./inline-message";

type InputProps = Omit<ComponentProps<"input">, "className"> & {
  label: string;
  /** Shown under the field as the shared inline message; sets aria-invalid and aria-describedby. */
  error?: ReactNode;
  className?: string;
};

/** Text input: label above in label-sm, 50px card field with a hairline border (DESIGN.md text-input). */
export function Input({ id, label, error, className, "aria-describedby": describedBy, ...props }: InputProps) {
  const autoId = useId();
  const inputId = id ?? autoId;
  const errorId = `${inputId}-error`;
  const hasError = error !== undefined && error !== null && error !== false;
  return (
    <div data-slot="input" className={cn("flex flex-col gap-2", className)}>
      <label htmlFor={inputId} className="type-label-sm text-ink">
        {label}
      </label>
      <input
        id={inputId}
        aria-invalid={hasError || undefined}
        aria-describedby={joinIds(describedBy, hasError && errorId)}
        className="h-[50px] w-full min-w-0 rounded-sm border border-hairline bg-card px-4 type-body text-ink placeholder:text-ink-2"
        {...props}
      />
      {hasError ? <InlineMessage id={errorId}>{error}</InlineMessage> : null}
    </div>
  );
}
