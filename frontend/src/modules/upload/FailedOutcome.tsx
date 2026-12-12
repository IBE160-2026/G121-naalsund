"use client";

import Link from "next/link";
import { useRef } from "react";

import { isSignedOutError } from "@/shared/api";
import { CoachMessage } from "@/shared/conversation";
import { notFoundOnApi404 } from "@/shared/layout";
import { Button, InlineMessage, LOAD_FAILED_COPY, buttonVariants } from "@/shared/ui";

import { FAILED_COPY as COPY, UPLOAD_COPY } from "./copy";
import { isNetworkError, isRetryNotAllowed, useRetryAnalysis } from "./useAnalysis";

/** The inline line for a failed retry, or null when there is nothing to show (none, or signed out). */
function retryErrorLine(error: unknown): string | null {
  if (error === null || isSignedOutError(error)) return null;
  if (isNetworkError(error)) return UPLOAD_COPY.network;
  if (isRetryNotAllowed(error)) return COPY.retryNotAllowed;
  return LOAD_FAILED_COPY.message;
}

type FailedOutcomeProps = {
  analysisId: string;
  hasClip: boolean;
  time: string;
  /** Runs once a retry's new view is in the cache (this outcome then unmounts): move focus on. */
  onRetried?: () => void;
};

/**
 * The failed outcome (Story 3.9): the coach says the failure was ours, then a primary "Try again"
 * (only while the clip exists, re-runs it via the retry endpoint) and a dark "New swing" link. A
 * failed retry shows one inline line under the actions. Mounted only while the view is `failed`,
 * so a retry error never outlives the failed view.
 */
export function FailedOutcome({ analysisId, hasClip, time, onRetried }: FailedOutcomeProps) {
  const retry = useRetryAnalysis(analysisId, onRetried);
  // One POST at a time: `isPending` reaches the render only after the notify scheduler runs.
  const inFlight = useRef(false);
  const newSwingRef = useRef<HTMLAnchorElement>(null);
  if (retry.error) notFoundOnApi404(retry.error);
  const line = retryErrorLine(retry.error);
  const canRetry = hasClip && !isRetryNotAllowed(retry.error);
  const onTryAgain = () => {
    if (inFlight.current) return;
    inFlight.current = true;
    retry.mutate(undefined, {
      onError: (error) => {
        // "Try again" is about to disappear: keep keyboard focus on the one action left.
        if (isRetryNotAllowed(error)) newSwingRef.current?.focus();
      },
      onSettled: () => {
        inFlight.current = false;
      },
    });
  };
  return (
    <div data-slot="failed-outcome" className="flex min-w-0 flex-col gap-6">
      <CoachMessage time={time}>{COPY.message}</CoachMessage>
      <div className="flex flex-col gap-3">
        <div data-slot="failed-actions" className="flex flex-col items-stretch gap-3 md:flex-row md:items-center">
          {canRetry ? (
            // aria-disabled, not disabled: a disabled button drops keyboard focus to <body>.
            <Button variant="primary" aria-disabled={retry.isPending || undefined} onClick={onTryAgain}>
              {COPY.tryAgain}
            </Button>
          ) : null}
          <Link ref={newSwingRef} href={COPY.newSwingHref} className={buttonVariants({ variant: "dark" })}>
            {COPY.newSwing}
          </Link>
        </div>
        {line !== null ? <InlineMessage>{line}</InlineMessage> : null}
      </div>
    </div>
  );
}
