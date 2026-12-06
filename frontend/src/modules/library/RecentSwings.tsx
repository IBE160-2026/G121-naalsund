"use client";

import { X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useId } from "react";

import { useRailNavigate } from "@/shared/layout";
import { Placeholder } from "@/shared/ui";

import { LIBRARY_COPY as COPY } from "./copy";
import { type RecentSwingRow, threadHref, useRecentSwings } from "./useRecentSwings";

const DAY_MONTH = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short" });
const DAY_MONTH_YEAR = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });

/** The rail row title in local time: "today", "11 Nov" this year, "11 Nov 2025" another year. */
export function railDate(iso: string, now: Date = new Date()): string {
  const date = new Date(iso);
  if (date.getFullYear() !== now.getFullYear()) return DAY_MONTH_YEAR.format(date);
  if (date.getMonth() === now.getMonth() && date.getDate() === now.getDate()) return COPY.today;
  return DAY_MONTH.format(date);
}

/** The meta line: copy for the state, or "label · band" from the server (empty when no label). */
export function railMeta(row: RecentSwingRow): string {
  switch (row.state) {
    case "analysing":
      return COPY.analysing;
    case "rejection":
      return COPY.cannotAnalyse;
    case "failed":
      return COPY.notAnalysed;
    default:
      if (!row.main_finding_label) return "";
      return row.band ? `${row.main_finding_label} · ${row.band}` : row.main_finding_label;
  }
}

const TILE = "block h-[42px] w-[38px] shrink-0 rounded-thumb";
const STROKE_PX = 1.4;
// rounded-thumb (6px) less half the stroke.
const TILE_RX = 6 - STROKE_PX / 2;

function Tile({ row }: { row: RecentSwingRow }) {
  if (row.state === "rejection") {
    return (
      <span data-slot="rail-swing-tile" data-tile="rejection" aria-hidden="true" className={`${TILE} relative bg-paper`}>
        <svg
          data-slot="rail-swing-tile-outline"
          aria-hidden="true"
          focusable="false"
          className="pointer-events-none absolute top-[0.7px] left-[0.7px] size-[calc(100%-1.4px)] overflow-visible"
        >
          <rect
            width="100%"
            height="100%"
            rx={TILE_RX}
            ry={TILE_RX}
            className="fill-none stroke-hairline"
            strokeWidth={STROKE_PX}
            strokeDasharray="3 3"
          />
        </svg>
        <X aria-hidden="true" className="absolute inset-0 m-auto size-4 text-ink-2" />
      </span>
    );
  }
  if (row.state === "result" && row.thumbnail_url !== null && row.playback_state !== "pending") {
    return (
      <span data-slot="rail-swing-tile" data-tile="thumbnail" className={`${TILE} overflow-hidden bg-keyframe-ground`}>
        {/* A cookie-authenticated API image: next/image adds nothing here. */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={row.thumbnail_url} alt="" className="size-full object-contain" />
      </span>
    );
  }
  return (
    <span data-slot="rail-swing-tile" data-tile="dashed" className={TILE}>
      <Placeholder className="size-full rounded-thumb px-0" />
    </span>
  );
}

/**
 * The rail's recent swings (Story 5.3, DESIGN.md rail-swing-row): a "Swings" heading and the latest
 * five threads as links (38px tile, local date, finding meta), the current thread
 * `aria-current="page"` on the card fill with a hairline border. Every value comes from the server.
 * Renders nothing while loading, on a load error, or when there is no thread yet.
 */
export function RecentSwings() {
  const { rows } = useRecentSwings();
  const pathname = usePathname();
  const onNavigate = useRailNavigate();
  const headingId = useId();
  if (rows.length === 0) return null;
  const now = new Date();
  return (
    <section data-slot="recent-swings" aria-labelledby={headingId} className="flex flex-col gap-2">
      <h2 id={headingId} className="px-3 type-label-sm text-ink-2">
        {COPY.swings}
      </h2>
      <ul className="flex flex-col gap-1">
        {rows.map((row) => {
          const href = threadHref(row.analysis_id);
          const meta = railMeta(row);
          return (
            <li key={row.row_id}>
              <Link
                href={href}
                data-slot="rail-swing-row"
                data-state={row.state}
                aria-current={pathname === href ? "page" : undefined}
                onClick={onNavigate}
                className="flex min-h-[60px] items-center gap-3 rounded-sm border border-transparent px-3 py-2 text-ink aria-[current=page]:border-hairline aria-[current=page]:bg-card"
              >
                <Tile row={row} />
                <span className="flex min-w-0 flex-1 flex-col">
                  <span className="type-row-title break-words text-ink">{railDate(row.created_at, now)}</span>
                  {meta ? <span className="type-meta break-words text-ink-2">{meta}</span> : null}
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
