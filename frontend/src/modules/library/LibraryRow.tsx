import { ChevronRight, Trash2 } from "lucide-react";
import Link from "next/link";
import { type MouseEvent, useId } from "react";

import type { LibraryRow as Row } from "@/shared/api";
import { ConfidenceBand } from "@/shared/evidence";
import { libraryClipHref } from "@/shared/layout";
import { Placeholder } from "@/shared/ui";

import { LIBRARY_COPY as COPY } from "./copy";

const DATE = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });

/** "11 Nov 2026" in the browser's local time zone. */
export function libraryDate(iso: string): string {
  return DATE.format(new Date(iso));
}

/** A clip row opens its clip detail; a clip-deleted row opens its analysis thread. */
export function libraryRowHref(row: Row): string {
  return row.clip_id !== null ? libraryClipHref(row.clip_id) : `/swing/${row.analysis_id}`;
}

const TILE = "size-[46px] shrink-0 rounded-thumb";

function Tile({ row }: { row: Row }) {
  if (row.state === "rejection") {
    return (
      <span data-slot="library-tile" data-tile="no-thumbnail" className={`${TILE} relative block`}>
        <Placeholder className="size-full rounded-thumb px-0" />
        <span className="sr-only">{COPY.noThumbnail}</span>
      </span>
    );
  }
  if (row.state === "clip_deleted" || row.playback_state === "pending" || row.thumbnail_url === null) {
    const tile = row.state === "clip_deleted" ? "clip-deleted" : row.playback_state === "pending" ? "pending" : "empty";
    return (
      <span data-slot="library-tile" data-tile={tile} className={`${TILE} block`}>
        <Placeholder className="size-full rounded-thumb px-0" />
      </span>
    );
  }
  return (
    <span
      data-slot="library-tile"
      data-tile="thumbnail"
      className={`${TILE} block overflow-hidden bg-keyframe-ground`}
    >
      {/* A cookie-authenticated API image: next/image adds nothing here. */}
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={row.thumbnail_url} alt="" className="size-full object-contain" />
    </span>
  );
}

function Finding({ row }: { row: Row }) {
  switch (row.state) {
    case "analysing":
      return <span>{COPY.analysing}</span>;
    case "rejection":
      return <span>{COPY.cannotAnalyse}</span>;
    case "failed":
      return <span>{COPY.notAnalysed}</span>;
    case "analysis_deleted":
      return <span>{COPY.analysisDeleted}</span>;
    case "clip_deleted":
      return <span>{COPY.clipDeleted}</span>;
    case "result":
      return (
        <>
          {row.main_finding_label ? <span>{row.main_finding_label}</span> : null}
          {row.band ? <ConfidenceBand level={row.band} /> : null}
        </>
      );
  }
}

/**
 * One library row (DESIGN.md list row, UX-DR38): the row is one link with a chevron, a 46px
 * tile, the local date as the title and the finding as the meta line. Every value comes from the
 * server; this only maps `state` / `playback_state` to copy and tiles. No play or save control.
 */
export function LibraryRowLink({ row }: { row: Row }) {
  const date = libraryDate(row.created_at);
  const title = row.state === "clip_deleted" ? COPY.clipDeletedTitle(date, row.main_finding_label) : date;
  const preparing = row.playback_state === "pending" && row.state !== "analysing";
  return (
    <Link
      href={libraryRowHref(row)}
      data-slot="library-row"
      data-state={row.state}
      className="flex min-h-14 min-w-0 flex-1 items-center gap-3 rounded-sm px-3 py-[5px] text-ink"
    >
      <Tile row={row} />
      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="type-row-title break-words text-ink">{title}</span>
        <span data-slot="library-finding" className="flex flex-wrap items-center gap-x-2 type-meta text-ink-2">
          <Finding row={row} />
        </span>
        {preparing ? <span className="type-meta text-ink-2">{COPY.preparingPlayback}</span> : null}
      </span>
      <ChevronRight aria-hidden="true" className="size-4 shrink-0 text-ink-2" />
    </Link>
  );
}

type LibraryRowCardProps = {
  row: Row;
  /** Open the delete-clip sheet for this row; `opener` is the trash button (focus returns to it). */
  onDelete: (row: Row, opener: HTMLButtonElement) => void;
};

/**
 * The library row card (Story 5.5): the row link and, for a clip row, a 44×44 ink-2 trash button
 * beside it in the same card (never inside the link). While the clip is being analysed the trash
 * is `aria-disabled` (still focusable), does nothing, and is described by the meta line under the
 * row. A clip-deleted row has no trash here (its analysis is deleted from Story 5.6's sheet).
 */
export function LibraryRowCard({ row, onDelete }: LibraryRowCardProps) {
  const hintId = useId();
  const analysing = row.state === "analysing";
  const onClick = (event: MouseEvent<HTMLButtonElement>) => {
    if (analysing) return;
    onDelete(row, event.currentTarget);
  };
  return (
    <div data-slot="library-card" className="flex flex-col rounded-sm border border-hairline bg-card">
      <div className="flex items-center">
        <LibraryRowLink row={row} />
        {row.clip_id !== null ? (
          <button
            type="button"
            data-slot="library-delete"
            aria-label={COPY.deleteClip}
            aria-disabled={analysing ? "true" : undefined}
            aria-describedby={analysing ? hintId : undefined}
            onClick={onClick}
            className="mr-1 inline-flex size-11 shrink-0 cursor-pointer items-center justify-center rounded-full text-ink-2 aria-disabled:cursor-not-allowed"
          >
            <Trash2 aria-hidden="true" className="size-5" />
          </button>
        ) : null}
      </div>
      {row.clip_id !== null && analysing ? (
        <p id={hintId} data-slot="library-delete-hint" className="px-3 pb-2 type-meta text-ink-2">
          {COPY.deleteWhileAnalysing}
        </p>
      ) : null}
    </div>
  );
}
