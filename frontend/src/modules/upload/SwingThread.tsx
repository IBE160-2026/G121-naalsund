"use client";

import { type ReactNode, useCallback, useMemo, useRef, useState } from "react";

import { ApiError, type AnalysisView, isSignedOutError } from "@/shared/api";
import {
  CoachMessage,
  CollapsedSystemLine,
  PlayerMessage,
  PoliteAnnouncer,
  TypingIndicator,
} from "@/shared/conversation";
import { EvidencePeekSpacer, useRegisterEvidence } from "@/shared/evidence";
import { JumpChips, ResultView } from "@/modules/result";
import { LibraryStatus, PageHeader, notFoundOnApi404 } from "@/shared/layout";
import { Button, InlineMessage, LoadFailed, Placeholder } from "@/shared/ui";

import { OUTCOME_COPY, UPLOAD_COPY as COPY } from "./copy";
import { analysisEvidence, failedEvidence, loadingEvidence } from "./evidence";
import { FailedOutcome } from "./FailedOutcome";
import { clockTime, threadDate } from "./format";
import { HeaderEvidenceChip } from "./HeaderEvidenceChip";
import { StepLog } from "./StepLogCard";
import { completionAnnouncement, failureAnnouncement, outcomeOf, resultMetaText, systemLineText } from "./outcome";
import { RejectionOutcome } from "./RejectionOutcome";
import { fpsLine, stepAnnouncements } from "./stepLog";
import { isNetworkError, useAnalysis } from "./useAnalysis";

const isActive = (view: AnalysisView) => view.status === "queued" || view.status === "running";
const showsSlowLine = (view: AnalysisView) => view.slow && view.status === "running";

/** The fps coach line appears once Pose is done (never on a rejection whose Pose stopped). */
const poseDone = (view: AnalysisView) => view.progress.steps.some((s) => s.id === "pose" && s.state === "done");
const visibleFpsLine = (view: AnalysisView) => (poseDone(view) ? fpsLine(view.fps) : null);

/** A stored result from an older engine schema: final, shown as one line (no retry loop). */
const isOutdated = (error: unknown) => error instanceof ApiError && error.code === "result_outdated";

/**
 * What a new poll adds for the polite region: step changes, then the fps line, the fps warning and
 * the slow line, each once, then the outcome or the failure once on a live transition
 * (queued/running → outcome or failed). A retry (failed → queued) says nothing of its own.
 */
function announcementsFor(prev: AnalysisView, next: AnalysisView): string[] {
  const out = stepAnnouncements(prev.progress.steps, next.progress.steps);
  const fps = visibleFpsLine(next);
  if (fps !== null && visibleFpsLine(prev) === null) out.push(fps);
  const warning = fps !== null ? next.fps_warning : null;
  if (warning !== null && (visibleFpsLine(prev) === null || prev.fps_warning === null)) out.push(warning);
  if (showsSlowLine(next) && !showsSlowLine(prev)) out.push(COPY.slow);
  if (isActive(prev) && outcomeOf(next) !== null) {
    const done = completionAnnouncement(next);
    if (done !== null) out.push(done);
  }
  if (isActive(prev)) {
    const failure = failureAnnouncement(next);
    if (failure !== null) out.push(failure);
  }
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
      // A retry (failed → queued/running) clears the old failure, so a second failure is read again.
      else if (seen.status === "failed" && isActive(live)) setMessage("");
    }
  }
  return message;
}

/**
 * Cold load (Story 4.7): dashed placeholders in the final positions of a finished result — the
 * collapsed system line, the coach lead, the verdict card, the feel cue and the explanation row.
 */
function ThreadPlaceholders() {
  return (
    <div aria-busy="true" data-slot="thread-placeholders" className="flex flex-col gap-6">
      <Placeholder className="h-[44px] w-full max-w-[420px] rounded-full" />
      <Placeholder className="h-[76px] w-full rounded-md" />
      <Placeholder className="h-[150px] w-full rounded-md" />
      <Placeholder className="h-[80px] w-full rounded-md" />
      <Placeholder className="h-[44px] w-full rounded-sm" />
    </div>
  );
}

/** The header meta: "Analysing…" while active, the result meta line on a result, else none. */
function headerMeta(view: AnalysisView | undefined): string | undefined {
  if (view === undefined) return undefined;
  if (isActive(view)) return COPY.analysing;
  if (view.status === "result") return resultMetaText(view);
  return undefined;
}

/**
 * `/swing/{analysisId}` (Story 3.5): the coach's request, the clip echo, the fps line once Pose has
 * reported it, the step log, the slow line, and "Coach is watching your swing…" while the analysis
 * is queued or running. Polls about once a second until a terminal status. At a `result` or
 * `rejection` (Story 3.8) the request and echo fold into a collapsed system line and the outcome
 * follows the step log. A `failed` analysis (Story 3.9) keeps the exchange unfolded ("analysed in
 * n s" would contradict "Nothing was analysed") and ends in the failed outcome with "Try again".
 *
 * The coach chat (Story 6.5) comes from the route layer through `renderChat` (this slice never
 * imports the chat slice): on a result it fills the result view's chat slot; while queued, running or
 * failed it ends the thread; never on a rejection. `askCoachTarget` (the composer's id, set only
 * while chat is on) adds the "Ask the coach" chip and the no-fault "Ask the coach about this".
 */
type SwingThreadProps = {
  analysisId: string;
  /** The coach chat for the analysis' status (the route layer composes it). */
  renderChat?: (status: AnalysisView["status"]) => ReactNode;
  /** The composer's id while chat is on. */
  askCoachTarget?: string;
};

export function SwingThread({ analysisId, renderChat, askCoachTarget }: SwingThreadProps) {
  const query = useAnalysis(analysisId);
  const view = query.data;
  const announcement = useAnnouncement(view, query.isFetchedAfterMount);
  // After a successful retry the failed outcome unmounts: keep keyboard focus in the thread.
  const stepLogRef = useRef<HTMLDivElement>(null);
  const focusStepLog = useCallback(() => stepLogRef.current?.focus(), []);

  if (query.error) notFoundOnApi404(query.error);
  const outdated = query.isError && isOutdated(query.error);
  const failed = query.isError && !isSignedOutError(query.error) && !outdated;
  const { refetch } = query;
  const retry = useCallback(() => void refetch(), [refetch]);
  // The Evidence panel fills in as polls bring new `partial_evidence`. Before the first load it shows
  // the dashed placeholders (Story 4.5), or the load-failure line if that load failed; an outdated
  // or signed-out read registers nothing.
  const coldState = view !== undefined ? "view" : failed ? "failed" : query.isError ? "none" : "loading";
  const evidence = useMemo(() => {
    if (view !== undefined) return analysisEvidence(view);
    if (coldState === "failed") return failedEvidence(retry);
    return coldState === "loading" ? loadingEvidence() : null;
  }, [view, coldState, retry]);
  useRegisterEvidence(evidence);
  const outdatedLine = (
    <p data-slot="result-outdated" className="type-body text-ink-2">
      {OUTCOME_COPY.outdated}
    </p>
  );

  let body;
  if (view !== undefined) {
    const active = isActive(view);
    const outcome = outcomeOf(view);
    const fps = visibleFpsLine(view);
    const startedAt = view.started_at ?? view.created_at;
    const finishedAt = view.finished_at ?? startedAt;
    const exchange = (
      <>
        <CoachMessage time={clockTime(view.created_at)}>{COPY.request}</CoachMessage>
        {view.clip ? (
          <PlayerMessage
            time={clockTime(view.created_at)}
            echo={{ fileName: view.clip.original_filename, durationMs: view.clip.duration_ms }}
          />
        ) : null}
      </>
    );
    body = (
      <div data-slot="swing-thread" className="flex min-w-0 flex-col gap-6">
        {outcome !== null ? (
          <CollapsedSystemLine summary={systemLineText(view)}>{exchange}</CollapsedSystemLine>
        ) : (
          exchange
        )}
        {fps !== null ? <CoachMessage time={clockTime(startedAt)}>{fps}</CoachMessage> : null}
        {fps !== null && view.fps_warning !== null ? (
          <InlineMessage variant="warning" role={null} className="-mt-3">
            {view.fps_warning}
          </InlineMessage>
        ) : null}
        <div ref={stepLogRef} tabIndex={-1} data-slot="step-log-focus" className="min-w-0 outline-none">
          <StepLog steps={view.progress.steps} />
        </div>
        {showsSlowLine(view) ? <CoachMessage time={clockTime(startedAt)}>{COPY.slow}</CoachMessage> : null}
        {active ? <TypingIndicator /> : null}
        {outcome === "rejection" ? (
          <RejectionOutcome reasons={view.result?.reasons ?? []} time={clockTime(finishedAt)} />
        ) : null}
        {outcome === "result" && view.result !== null ? (
          <ResultView
            result={view.result}
            time={clockTime(finishedAt)}
            chat={renderChat?.("result")}
            askCoachTarget={askCoachTarget}
          />
        ) : null}
        {view.status === "failed" ? (
          <FailedOutcome
            analysisId={analysisId}
            hasClip={view.clip !== null}
            time={clockTime(finishedAt)}
            onRetried={focusStepLog}
          />
        ) : null}
        {outdated ? outdatedLine : null}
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
        {active || view.status === "failed" ? renderChat?.(view.status) : null}
      </div>
    );
  } else if (outdated) {
    body = outdatedLine;
  } else if (failed) {
    body = <LoadFailed onRetry={retry} />;
  } else {
    body = <ThreadPlaceholders />;
  }

  const terminal = view !== undefined && outcomeOf(view) !== null;
  return (
    <div className="flex min-w-0 flex-1 flex-col gap-6">
      {/* Below 768px the top bar is the header (Story 4.11): title, meta and the library status there. */}
      <PageHeader
        title={view ? threadDate(view.created_at) : COPY.loadingTitle}
        meta={headerMeta(view)}
        phoneCompact
        library={terminal ? { clipId: view.clip?.clip_id ?? null } : undefined}
        action={
          terminal ? (
            <div data-slot="header-status" className="flex items-center gap-4">
              <HeaderEvidenceChip />
              <LibraryStatus clipId={view.clip?.clip_id ?? null} />
            </div>
          ) : (
            <HeaderEvidenceChip />
          )
        }
      />
      {view !== undefined && outcomeOf(view) === "result" && view.result !== null ? (
        <JumpChips result={view.result} askCoachTarget={askCoachTarget} />
      ) : null}
      {body}
      <PoliteAnnouncer message={announcement} />
      <EvidencePeekSpacer />
    </div>
  );
}
