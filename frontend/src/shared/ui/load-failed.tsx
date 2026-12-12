"use client";

import { cn } from "@/lib/utils";

import { Button } from "./button";
import { InlineMessage } from "./inline-message";

export const LOAD_FAILED_COPY = {
  message: "Couldn't load this. Try again.",
  retry: "Try again",
} as const;

type LoadFailedProps = {
  /** Refetch what failed. */
  onRetry: () => void;
  className?: string;
};

/** The shared load-failure line (UX-DR45, UX-DR46): inline message + a secondary "Try again". */
export function LoadFailed({ onRetry, className }: LoadFailedProps) {
  return (
    <div data-slot="load-failed" className={cn("flex flex-col items-start gap-3", className)}>
      <InlineMessage>{LOAD_FAILED_COPY.message}</InlineMessage>
      <Button variant="secondary" onClick={onRetry}>
        {LOAD_FAILED_COPY.retry}
      </Button>
    </div>
  );
}
