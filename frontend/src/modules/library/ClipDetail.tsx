"use client";

import Link from "next/link";
import { useState } from "react";

import { cn } from "@/lib/utils";
import { type LibraryRow, isSignedOutError } from "@/shared/api";
import { PageHeader, SWINGS_HREF, notFoundOnApi404 } from "@/shared/layout";
import { LoadFailed, Placeholder, buttonVariants } from "@/shared/ui";

import { LIBRARY_COPY as COPY } from "./copy";
import { libraryDate } from "./LibraryRow";
import { useClip } from "./useClip";

/** The video frame's box: 16:9 on keyframe ground, `rounded-md` (DESIGN.md, UX clip detail). */
const FRAME = "aspect-video w-full rounded-md";

/** The header meta as one plain string: copy for the state, or "label · band" from the server. */
export function clipMeta(row: LibraryRow): string | undefined {
  switch (row.state) {
    case "analysing":
      return COPY.analysing;
    case "rejection":
      return COPY.cannotAnalyse;
    case "failed":
      return COPY.notAnalysed;
    case "analysis_deleted":
      return COPY.analysisDeleted;
    case "clip_deleted":
      return COPY.clipDeleted;
    case "result":
      if (!row.main_finding_label) return undefined;
      return row.band ? `${row.main_finding_label} · ${row.band}` : row.main_finding_label;
  }
}

function Unplayable({ children }: { children: string }) {
  return (
    <div
      data-slot="clip-unplayable"
      className={cn(FRAME, "flex items-center justify-center border border-hairline bg-card px-4 text-center")}
    >
      <p className="type-body text-ink-2">{children}</p>
    </div>
  );
}

function ClipFrame({ clipId, row }: { clipId: string; row: LibraryRow }) {
  // Local to this clip: a new clip ID starts without the browser error.
  const [brokenFor, setBrokenFor] = useState<string | null>(null);

  if (row.playback_state === "pending") {
    return <Placeholder label={COPY.preparingPlayback} className={FRAME} />;
  }
  if (row.playback_state === "failed") return <Unplayable>{COPY.playbackFailed}</Unplayable>;
  if (brokenFor === clipId) return <Unplayable>{COPY.browserCannotPlay}</Unplayable>;
  return (
    <div data-slot="clip-frame" className={cn(FRAME, "overflow-hidden bg-keyframe-ground")}>
      <video
        controls
        playsInline
        preload="metadata"
        src={`/api/clips/${clipId}/video`}
        poster={row.thumbnail_url ?? undefined}
        onError={() => setBrokenFor(clipId)}
        className="size-full object-contain"
      />
    </div>
  );
}

function Loading() {
  return (
    <div aria-busy="true" data-slot="clip-loading" className="flex flex-1 flex-col gap-6">
      <div className="flex flex-col gap-1.5 border-b border-hairline pb-4">
        <Placeholder className="h-[28px] w-full max-w-[160px] rounded-bar" />
        <Placeholder className="h-[16px] w-full max-w-[200px] rounded-bar" />
      </div>
      <Placeholder className={FRAME} />
      <Placeholder className="h-14 w-full max-w-[200px] rounded-full md:h-13" />
    </div>
  );
}

/**
 * `/library/{clipId}` (Story 5.4, UX clip detail): the local date and the finding as the header,
 * the clip in a native `<video>` (cookie-authenticated, Range-served; it never starts by itself) on keyframe
 * ground, and "Open analysis" while an analysis exists. Polls about once a second while the
 * playback copy is pending. Every value comes from the server; this only maps `state` /
 * `playback_state` to copy. No save control.
 */
export function ClipDetail({ clipId }: { clipId: string }) {
  const query = useClip(clipId);
  const row = query.data;

  if (query.error) notFoundOnApi404(query.error);

  if (row === undefined) {
    if (query.isError && !isSignedOutError(query.error)) {
      return <LoadFailed onRetry={() => void query.refetch()} />;
    }
    return <Loading />;
  }

  return (
    <div data-slot="clip-detail" className="flex flex-1 flex-col gap-6">
      <PageHeader title={libraryDate(row.created_at)} meta={clipMeta(row)} backHref={SWINGS_HREF} />
      <ClipFrame clipId={clipId} row={row} />
      {row.analysis_id !== null ? (
        <Link
          href={`/swing/${row.analysis_id}`}
          className={cn(buttonVariants({ variant: "primary" }), "w-full md:w-auto md:self-start")}
        >
          {COPY.openAnalysis}
        </Link>
      ) : null}
    </div>
  );
}
