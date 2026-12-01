"use client";

import { useId, type ComponentProps, type ReactNode } from "react";

import { cn } from "@/lib/utils";

import { joinIds } from "./describedby";
import { InlineMessage } from "./inline-message";

type CheckboxProps = Omit<ComponentProps<"input">, "type" | "className" | "children"> & {
  label: ReactNode;
  error?: ReactNode;
  className?: string;
};

/**
 * Native checkbox (DESIGN.md consent-checkbox): a 22px box, card fill and 1.4px ink-2 border;
 * ticked = ink fill with a paper check. The label is part of the target, at least 44 x 44px.
 * Space and a click on the label toggle it natively; focus shows the global ring on the box.
 */
export function Checkbox({ id, label, error, className, "aria-describedby": describedBy, ...props }: CheckboxProps) {
  const autoId = useId();
  const inputId = id ?? autoId;
  const errorId = `${inputId}-error`;
  const hasError = error !== undefined && error !== null && error !== false;
  return (
    <div data-slot="checkbox" className={cn("flex flex-col gap-1", className)}>
      <label
        htmlFor={inputId}
        data-slot="checkbox-target"
        className="flex min-h-11 min-w-11 cursor-pointer items-start gap-3 py-[11px] has-disabled:cursor-not-allowed"
      >
        <span className="relative inline-flex size-[22px] shrink-0">
          <input
            id={inputId}
            type="checkbox"
            aria-invalid={hasError || undefined}
            aria-describedby={joinIds(describedBy, hasError && errorId)}
            className="peer m-0 size-[22px] shrink-0 cursor-pointer appearance-none rounded-pin border-[1.4px] border-ink-2 bg-card checked:border-ink checked:bg-ink disabled:cursor-not-allowed"
            {...props}
          />
          <svg
            aria-hidden="true"
            focusable="false"
            viewBox="0 0 22 22"
            className="pointer-events-none absolute inset-0 hidden size-[22px] fill-none stroke-ink-on-dark peer-checked:block"
          >
            <path d="M6 11.5 9.5 15 16 7.5" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </span>
        <span className="min-w-0 flex-1 type-body text-ink">{label}</span>
      </label>
      {hasError ? <InlineMessage id={errorId}>{error}</InlineMessage> : null}
    </div>
  );
}
