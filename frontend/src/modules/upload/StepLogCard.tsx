import type { StepProgress } from "@/shared/api";
import { cn } from "@/lib/utils";

import { STEP_COUNT, STEP_NAMES, UPLOAD_COPY as COPY } from "./copy";
import { type Circle, circleFor, doneCount } from "./stepLog";

/** A 20px status circle (geometry from mockups/02-upload.svg). Decorative; the state word is sr-only. */
function StatusCircle({ circle }: { circle: Circle }) {
  return (
    <svg
      viewBox="0 0 20 20"
      width={20}
      height={20}
      aria-hidden="true"
      focusable="false"
      data-circle={circle}
      className="shrink-0"
    >
      {circle === "done" ? (
        <>
          <circle cx="10" cy="10" r="10" className="fill-confidence-high" />
          <path
            d="M6 10 L9 13 L14.5 6.5"
            className="fill-none stroke-on-confidence"
            strokeWidth={1.8}
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </>
      ) : circle === "stopped" ? (
        <>
          <circle cx="10" cy="10" r="8.8" className="fill-card stroke-ink-2" strokeWidth={1.6} />
          <path
            d="M7 7 L13 13 M13 7 L7 13"
            className="fill-none stroke-ink-2"
            strokeWidth={1.6}
            strokeLinecap="round"
          />
        </>
      ) : (
        <>
          <circle
            cx="10"
            cy="10"
            r={circle === "running" ? 8.8 : 9.2}
            className="fill-card stroke-hairline"
            strokeWidth={circle === "running" ? 2.4 : 1.6}
          />
          {circle === "running" ? (
            <path
              d="M10 1.2 A8.8 8.8 0 0 1 18.8 10"
              className="fill-none stroke-clay"
              strokeWidth={2.6}
              strokeLinecap="round"
            />
          ) : null}
        </>
      )}
    </svg>
  );
}

type StepLogProps = {
  steps: readonly StepProgress[];
  className?: string;
};

/**
 * The step log (UX-DR32): one card, five rows (Pose · Swing events · Measurements · Rule table ·
 * Explanation) with status circles joined by a vertical hairline, the engine's detail in mono on
 * the right, and a 4px clay progress bar with "n of 5". States come only from `progress.steps`.
 */
export function StepLog({ steps, className }: StepLogProps) {
  const done = doneCount(steps);
  return (
    <div
      data-slot="step-log"
      className={cn("flex min-w-0 flex-col gap-4 rounded-md border border-hairline bg-card px-4 py-5 md:px-6", className)}
    >
      <ol role="list" aria-label={COPY.stepLogLabel} className="flex flex-col">
        {steps.map((step, index) => {
          const circle = circleFor(step.state);
          const last = index === steps.length - 1;
          return (
            <li key={step.id} data-slot="step-row" data-state={step.state} className="flex min-w-0 gap-3">
              <div className="flex shrink-0 flex-col items-center">
                <StatusCircle circle={circle} />
                {last ? null : <span aria-hidden="true" className="min-h-4 w-px flex-1 bg-hairline" />}
              </div>
              <div
                className={cn(
                  "flex min-w-0 flex-1 flex-col gap-0.5 md:flex-row md:items-baseline md:justify-between md:gap-4",
                  last ? "" : "pb-4",
                )}
              >
                <span
                  className={cn(
                    "type-step-name shrink-0",
                    circle === "pending" ? "text-ink-2" : "text-ink",
                  )}
                >
                  {STEP_NAMES[step.id]}
                  <span className="sr-only">, {COPY.stateWord[step.state === "skipped" ? "skipped" : circle]}</span>
                </span>
                {step.detail ? (
                  <span data-slot="step-detail" className="min-w-0 type-mono-meta break-words text-ink-2 md:text-right">
                    {step.detail}
                  </span>
                ) : null}
              </div>
            </li>
          );
        })}
      </ol>
      <div data-slot="step-progress" className="flex items-center gap-3">
        <div aria-hidden="true" className="h-1 min-w-0 flex-1 rounded-full bg-hairline">
          <div
            data-slot="step-progress-fill"
            className="h-1 rounded-full bg-clay"
            style={{ width: `${(done / STEP_COUNT) * 100}%` }}
          />
        </div>
        <span className="shrink-0 type-mono-meta text-ink-2">{COPY.progress(done)}</span>
      </div>
    </div>
  );
}
