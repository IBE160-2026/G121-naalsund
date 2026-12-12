"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { type ChangeEvent, useId, useLayoutEffect, useRef, useState } from "react";

import {
  ApiError,
  type UploadLimits,
  UploadNetworkError,
  isSignedOutError,
  queryKeys,
  uploadClip,
  useConfig,
  useMe,
} from "@/shared/api";
import { CoachMessage, DisabledComposer, PlayerMessage } from "@/shared/conversation";
import { useRegisterEvidence } from "@/shared/evidence";
import { PageHeader } from "@/shared/layout";
import { Button, InlineMessage, LoadFailed, Placeholder } from "@/shared/ui";

import { Checklist } from "./Checklist";
import { readClipInfo } from "./clipInfo";
import { LIBRARY_HREF, NEW_SWING_COPY as COPY, UPLOAD_COPY } from "./copy";
import { DropZone } from "./DropZone";
import { newSwingEvidence } from "./evidence";
import { HeaderEvidenceChip } from "./HeaderEvidenceChip";
import { clockTime } from "./format";
import { precheckClip } from "./precheck";
import { type ChosenClip, ReadyToSend } from "./ReadyToSend";
import { type UploadMessage, type UploadProblem, refusalMessage } from "./uploadMessages";
import { useIsDesktop } from "./useIsDesktop";

type Phase =
  | { kind: "idle" }
  /** Reading the clip's length and first frame in the browser. */
  | { kind: "checking" }
  /** Phone only: the clip waits for "Send to the coach". */
  | { kind: "ready"; clip: ChosenClip; time: string }
  | { kind: "sending"; clip: ChosenClip; progress: number; time: string }
  /** `201` came back; the page is moving to the thread. */
  | { kind: "sent"; clip: ChosenClip; time: string };

type Problem = { message: UploadMessage; clip: ChosenClip | null };

const MIME: Record<string, string> = { mp4: "video/mp4", mov: "video/quicktime" };

/** `accept` for the picker, from the config formats: MIME types plus extensions. */
function acceptFor(limits: UploadLimits): string {
  return limits.formats.flatMap((f) => (MIME[f] ? [MIME[f], `.${f}`] : [`.${f}`])).join(",");
}

/** The pre-upload Evidence model: one object, so registering it never changes identity. */
const PRE_UPLOAD_EVIDENCE = newSwingEvidence();

const nowClock = () => clockTime(new Date().toISOString());

/** No answer from the backend: the connection failed, or the proxy answered for a stopped backend. */
function problemFor(error: unknown): UploadProblem {
  if (error instanceof UploadNetworkError) return { kind: "network" };
  if (error instanceof ApiError) {
    if (error.code === "unknown_error" && [502, 503, 504].includes(error.status)) return { kind: "network" };
    return { kind: "server", code: error.code };
  }
  return { kind: "server", code: "unknown_error" };
}

function NewSwingPlaceholders() {
  return (
    <div aria-busy="true" data-slot="new-swing-placeholders" className="flex flex-col gap-6">
      <Placeholder className="h-[300px] w-full rounded-md" />
      <Placeholder className="h-[240px] w-full rounded-lg" />
      <Placeholder className="h-[52px] w-full rounded-full" />
    </div>
  );
}

/**
 * `/swing/new` (Story 3.6): the coach asks for one clip with the filming checklist, the drop zone
 * takes it (desktop sends at once; the phone shows the ready-to-send preview first), the upload echo
 * shows the thumbnail, name, length and progress, and on `201` the URL becomes `/swing/{id}`.
 * Limits come only from `/api/config` and `/api/me`; the client checks are advisory.
 */
export function NewSwing() {
  const config = useConfig();
  const me = useMe();
  const router = useRouter();
  const queryClient = useQueryClient();
  const isDesktop = useIsDesktop();
  useRegisterEvidence(PRE_UPLOAD_EVIDENCE);

  const [coachTime] = useState(nowClock);
  const [phase, setPhaseState] = useState<Phase>({ kind: "idle" });
  const [problem, setProblem] = useState<Problem | null>(null);
  const [serverFull, setServerFull] = useState(false);

  const inputRef = useRef<HTMLInputElement>(null);
  const phaseRef = useRef<Phase>(phase);
  const controllerRef = useRef<AbortController | null>(null);
  const mountedRef = useRef(false);
  const visitRef = useRef(0);
  const messageId = useId();

  const setPhase = (next: Phase) => {
    phaseRef.current = next;
    setPhaseState(next);
  };

  // Leaving the page mid-upload cancels it: nothing half-sent keeps running behind the player.
  // A clip still being read when the page goes is dropped too (see `take`).
  // With `cacheComponents`, Next keeps a visited page in React `<Activity>` and only hides it, so
  // this cleanup also runs when the player navigates away, and the state survives to the next
  // visit. Reset the transient upload state here, so every visit to `/swing/new` starts fresh
  // (no old echo, no disabled drop zone, no stale message). `useLayoutEffect` runs the reset
  // synchronously as the page is hidden, so no stale frame shows on return. `visitRef` changes on
  // every hide, so a clip read that finishes after the player came back is still ignored.
  useLayoutEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      visitRef.current += 1;
      controllerRef.current?.abort();
      controllerRef.current = null;
      setPhase({ kind: "idle" });
      setProblem(null);
      setServerFull(false);
    };
  }, []);

  const limits = config.data?.upload;
  // Only a query with nothing to show is a load failure: a failed background refetch keeps the view.
  const loadError = [config.data ? null : config.error, me.data ? null : me.error].find(
    (e) => e && !isSignedOutError(e),
  );
  if (loadError) {
    return (
      <div className="flex min-w-0 flex-1 flex-col gap-6">
        <PageHeader title={COPY.title} action={<HeaderEvidenceChip />} />
        <LoadFailed
          onRetry={() => {
            void config.refetch();
            void me.refetch();
          }}
        />
      </div>
    );
  }
  if (!limits || !me.data) {
    return (
      <div className="flex min-w-0 flex-1 flex-col gap-6">
        <PageHeader title={COPY.title} action={<HeaderEvidenceChip />} />
        <NewSwingPlaceholders />
      </div>
    );
  }

  const uploading = phase.kind === "sending" || phase.kind === "sent";
  const full = !uploading && (serverFull || me.data.clips_count >= limits.max_clips_per_player);
  const busy = () => {
    const kind = phaseRef.current.kind;
    return kind === "checking" || kind === "sending" || kind === "sent";
  };

  const send = async (clip: ChosenClip) => {
    if (busy()) return;
    const controller = new AbortController();
    controllerRef.current = controller;
    const time = nowClock();
    setProblem(null);
    setPhase({ kind: "sending", clip, progress: 0, time });
    try {
      const out = await uploadClip(clip.file, {
        signal: controller.signal,
        onProgress: (progress) => {
          const current = phaseRef.current;
          if (current.kind === "sending" && current.clip === clip) setPhase({ ...current, progress });
        },
      });
      // The clip is stored either way, so the library count is refreshed even if the page has gone.
      void queryClient.invalidateQueries({ queryKey: queryKeys.me });
      if (controller.signal.aborted) return; // The page was left (or hidden) as the answer came in.
      setPhase({ kind: "sent", clip, time });
      router.replace(`/swing/${out.analysis_id}`);
    } catch (error) {
      if (controller.signal.aborted) return;
      setPhase({ kind: "idle" });
      if (isSignedOutError(error)) return; // The registered handler is taking the player to sign in.
      const failure = problemFor(error);
      if (failure.kind === "server" && failure.code === "library_full") {
        setServerFull(true);
        // The reset on hide clears `serverFull`, so `/api/me` must carry the full state after a return.
        void queryClient.invalidateQueries({ queryKey: queryKeys.me });
      }
      setProblem({ message: refusalMessage(failure, { browserSeconds: clip.durationS, limits }), clip });
    }
  };

  const take = async (file: File | undefined) => {
    if (!file || busy()) return;
    setProblem(null);
    const refuse = (refusal: NonNullable<ReturnType<typeof precheckClip>>) => {
      setPhase({ kind: "idle" });
      setProblem({ message: refusalMessage(refusal, { browserSeconds: null, limits }), clip: null });
    };
    // The extension first, before the browser spends time on a file that is not a clip.
    const byName = precheckClip({ name: file.name, size: 0, durationS: null }, limits);
    if (byName) return refuse(byName);
    const wasDesktop = isDesktop;
    const visit = visitRef.current;
    setPhase({ kind: "checking" });
    const info = await readClipInfo(file);
    if (!mountedRef.current || visitRef.current !== visit) return;
    const refusal = precheckClip({ name: file.name, size: file.size, durationS: info.durationS }, limits);
    if (refusal) return refuse(refusal);
    const clip: ChosenClip = { file, durationS: info.durationS, thumbnailUrl: info.thumbnailUrl };
    if (wasDesktop) {
      setPhase({ kind: "idle" });
      void send(clip);
    } else {
      setPhase({ kind: "ready", clip, time: nowClock() });
    }
  };

  const onInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    // Reset, so choosing the same file again after a refusal still fires a change.
    event.target.value = "";
    void take(file);
  };
  const openPicker = () => inputRef.current?.click();

  const message: UploadMessage | null = full
    ? refusalMessage({ kind: "server", code: "library_full" }, { browserSeconds: null, limits })
    : (problem?.message ?? null);
  const retryClip = problem?.clip ?? null;
  const echoClip = phase.kind === "sending" || phase.kind === "sent" ? phase : null;
  const dropDisabled = full || phase.kind === "checking" || uploading;

  return (
    <div className="flex min-w-0 flex-1 flex-col gap-6">
      <PageHeader title={COPY.title} action={<HeaderEvidenceChip />} />
      <div data-slot="new-swing" className="flex min-w-0 flex-col gap-6">
        <CoachMessage time={coachTime}>
          <div className="flex flex-col gap-4">
            <p>{UPLOAD_COPY.request}</p>
            <Checklist />
          </div>
        </CoachMessage>

        {echoClip ? (
          <PlayerMessage
            time={echoClip.time}
            echo={{
              fileName: echoClip.clip.file.name,
              durationMs: echoClip.clip.durationS === null ? null : Math.round(echoClip.clip.durationS * 1000),
              thumbnailUrl: echoClip.clip.thumbnailUrl,
              progress: echoClip.kind === "sent" ? 1 : echoClip.progress,
            }}
          />
        ) : null}

        <input
          ref={inputRef}
          type="file"
          accept={acceptFor(limits)}
          aria-label={COPY.inputLabel}
          tabIndex={-1}
          disabled={dropDisabled}
          onChange={onInputChange}
          data-slot="clip-input"
          className="sr-only"
        />

        {phase.kind === "ready" ? (
          <ReadyToSend
            clip={phase.clip}
            limits={limits}
            time={phase.time}
            onSend={() => void send(phase.clip)}
            onChooseDifferent={openPicker}
          />
        ) : (
          <div className="flex min-w-0 flex-col gap-3">
            <DropZone
              limits={limits}
              disabled={dropDisabled}
              full={full}
              onChoose={openPicker}
              onDrop={(files) => void take(files[0])}
              describedBy={message ? messageId : undefined}
            />
            {message ? (
              <div data-slot="upload-message" className="flex flex-col items-start gap-3">
                <InlineMessage id={messageId}>{message.text}</InlineMessage>
                {message.action === "retry" && retryClip ? (
                  <Button variant="secondary" onClick={() => void send(retryClip)}>
                    {UPLOAD_COPY.retry}
                  </Button>
                ) : null}
                {message.action === "library" ? (
                  <Link
                    href={LIBRARY_HREF}
                    className="inline-flex min-h-11 items-center type-body text-ink underline underline-offset-2"
                  >
                    {COPY.libraryLink}
                  </Link>
                ) : null}
              </div>
            ) : null}
          </div>
        )}

        <DisabledComposer />
      </div>
    </div>
  );
}
