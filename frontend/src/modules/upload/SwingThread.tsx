"use client";

import { useMemo, useState } from "react";

import { ApiError, type AnalysisView, isSignedOutError } from "@/shared/api";
import { CoachMessage, PlayerMessage, PoliteAnnouncer, TypingIndicator } from "@/shared/conversation";
import { EvidencePeekSpacer, useRegisterEvidence } from "@/shared/evidence";
import { PageHeader, notFoundOnApi404 } from "@/shared/layout";
import { Button, InlineMessage, LoadFailed, Placeholder } from "@/shared/ui";

import { UPLOAD_COPY as COPY } from "./copy";
import { analysisEvidence } from "./evidence";
import { clockTime, threadDate } from "./format";
import { HeaderEvidenceChip } from "./HeaderEvidenceChip";
import { StepLog } from "./StepLogCard";
import { fpsLine, stepAnnouncements } from "./stepLog";
import { useAnalysis } from "./useAnalysis";

const isActive = (view: AnalysisView) => view.status === "queued" || view.status === "running";
const showsSlowLine = (view: AnalysisView) => view.slow && view.status === "running";

/** No answer from the backend: the fetch itself failed, or Caddy answered for a stopped backend. */
export function isNetworkError(error: unknown): boolean {
  return !(error instanceof ApiError) || [502, 503, 504].includes(error.status);
}

/** What a new poll adds for the polite region: step changes, then the fps and slow lines, each once. */
function announcementsFor(prev: AnalysisView, next: AnalysisView): string[] {
  const out = stepAnnouncements(prev.progress.steps, next.progress.steps);
  const fps = fpsLine(next.fps);
  if (fps !== null && prev.fps === null) out.push(fps);
  if (showsSlowLine(next) && !showsSlowLine(prev)) out.push(COPY.slow);
  return out;
}

/**
 * The announcer's text: rebuilt only when a poll changed something, never for the first load. Only
 * views fetched after this mount count: a cached view from an earlier visit is never the baseline,
 * so reopening the thread does not replay what happened while the player was away.
 */
function useAnnouncement(view: AnalysisView | undefined, fetchedAfterMount: boolean): string {
  const live = fetchedAfterMount ? view : undefined;
  const [seen, setSeen] = useState<AnalysisView | undefined>(undefined);
  const [message, setMessage] = useState("");
  if (live !== undefined && live !== seen) {
    // Adjusting state while rendering (React's "previous value" pattern): no effect, no extra pass.
    setSeen(live);
    if (seen !== undefined) {
      const said = announcementsFor(seen, live);
      if (said.length > 0) setMessage(said.join(" "));
    }
  }
  return message;
}

function ThreadPlaceholders() {
  return (
    <div aria-busy="true" data-slot="thread-placeholders" className="flex flex-col gap-6">
      <Placeholder className="h-[96px] w-full rounded-md" />
      <Placeholder className="ml-auto h-[96px] w-full max-w-[296px] rounded-lg" />
      <Placeholder className="h-[300px] w-full rounded-md" />
      <Placeholder className="h-[32px] w-full max-w-[320px] rounded-full" />
    </div>
  );
}

/**
 * `/swing/{analysisId}` (Story 3.5): the coach's request, the clip echo, the fps line once Pose has
 * reported it, the step log, the slow line, and "Coach is watching your swing…" while the analysis
 * is queued or running. Polls about once a second until a terminal status; the outcome UI is 3.8/3.9.
 */
export function SwingThread({ analysisId }: { analysisId: string }) {
  const query = useAnalysis(analysisId);
  const view = query.data;
  const announcement = useAnnouncement(view, query.isFetchedAfterMount);
  // The Evidence panel fills in as polls bring new `partial_evidence`; nothing before the first load.
  const evidence = useMemo(() => (view ? analysisEvidence(view) : null), [view]);
  useRegisterEvidence(evidence);

  if (query.error) notFoundOnApi404(query.error);
  const failed = query.isError && !isSignedOutError(query.error);
  const retry = () => void query.refetch();

  let body;
  if (view !== undefined) {
    const active = isActive(view);
    const fps = fpsLine(view.fps);
    const startedAt = view.started_at ?? view.created_at;
    body = (
      <div data-slot="swing-thread" className="flex min-w-0 flex-col gap-6">
        <CoachMessage time={clockTime(view.created_at)}>{COPY.request}</CoachMessage>
        {view.clip ? (
          <PlayerMessage
            time={clockTime(view.created_at)}
            echo={{ fileName: view.clip.original_filename, durationMs: view.clip.duration_ms }}
          />
        ) : null}
        {fps !== null ? <CoachMessage time={clockTime(startedAt)}>{fps}</CoachMessage> : null}
        <StepLog steps={view.progress.steps} />
        {showsSlowLine(view) ? <CoachMessage time={clockTime(startedAt)}>{COPY.slow}</CoachMessage> : null}
        {active ? <TypingIndicator /> : null}
        {failed ? (
          isNetworkError(query.error) ? (
            <div data-slot="network-error" className="flex flex-col items-start gap-3">
              <InlineMessage>{COPY.network}</InlineMessage>
              <Button variant="secondary" onClick={retry}>
                {COPY.retry}
              </Button>
            </div>
          ) : (
            <LoadFailed onRetry={retry} />
          )
        ) : null}
      </div>
    );
  } else if (failed) {
    body = <LoadFailed onRetry={retry} />;
  } else {
    body = <ThreadPlaceholders />;
  }

  return (
    <div className="flex min-w-0 flex-1 flex-col gap-6">
      <PageHeader
        title={view ? threadDate(view.created_at) : COPY.loadingTitle}
        meta={view && isActive(view) ? COPY.analysing : undefined}
        action={<HeaderEvidenceChip />}
      />
      {body}
      <PoliteAnnouncer message={announcement} />
      <EvidencePeekSpacer />
    </div>
  );
}
