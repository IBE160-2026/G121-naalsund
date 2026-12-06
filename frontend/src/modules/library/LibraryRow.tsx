import { ChevronRight } from "lucide-react";
import Link from "next/link";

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
 * One library row (DESIGN.md list row, UX-DR38): the whole card is one link with a chevron, a 46px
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
      className="flex min-h-14 items-center gap-3 rounded-sm border border-hairline bg-card px-3 py-[5px] text-ink"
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
