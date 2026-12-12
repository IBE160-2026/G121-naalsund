import { ChevronRight } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import type { AnalysisListRow } from "@/shared/api";
import { ConfidenceBand } from "@/shared/evidence";

import { Placeholder } from "./placeholder";

/** Copy of the shared analysis row (UX-DR40; Story 5.6 wording, shared with `/history` in Story 7.1). */
export const ANALYSIS_ROW_COPY = {
  analysing: "Analysing…",
  cannotAnalyse: "Cannot analyse",
  notAnalysed: "Not analysed",
  clipInLibrary: "clip in swing library",
  clipDeleted: "clip deleted",
  /** The row title is "date · finding" (only the date when there is no finding label). */
  title: (date: string, finding: string | null) => (finding ? `${date} · ${finding}` : date),
} as const;

const DAY_MONTH = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short" });
const DAY_MONTH_YEAR = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });

/** "9 Nov" in the browser's local time zone; "9 Nov 2025" when it is not the current year. */
export function analysisDate(iso: string, now: Date = new Date()): string {
  const date = new Date(iso);
  return date.getFullYear() === now.getFullYear() ? DAY_MONTH.format(date) : DAY_MONTH_YEAR.format(date);
}

/** The finding part of the row title, mapped straight from the server's status and label. */
function finding(row: AnalysisListRow): string | null {
  switch (row.status) {
    case "queued":
    case "running":
      return ANALYSIS_ROW_COPY.analysing;
    case "rejection":
      return ANALYSIS_ROW_COPY.cannotAnalyse;
    case "failed":
      return ANALYSIS_ROW_COPY.notAnalysed;
    case "result":
      return row.main_finding_label;
  }
}

function RowContent({ row }: { row: AnalysisListRow }) {
  return (
    <span className="flex min-w-0 flex-1 flex-col gap-0.5">
      <span className="type-row-title break-words text-ink">
        {ANALYSIS_ROW_COPY.title(analysisDate(row.created_at), finding(row))}
      </span>
      <span data-slot="analysis-meta" className="flex flex-wrap items-center gap-x-2">
        {row.status === "result" && row.band !== null ? <ConfidenceBand level={row.band} /> : null}
        <span data-slot="analysis-clip" className="type-meta text-ink-2">
          {row.clip_id !== null ? ANALYSIS_ROW_COPY.clipInLibrary : ANALYSIS_ROW_COPY.clipDeleted}
        </span>
      </span>
    </span>
  );
}

type AnalysisRowProps = {
  row: AnalysisListRow;
  /** The whole row becomes one link with a chevron (`/history`). Never used together with `action`. */
  href?: string;
  /** A trailing control beside the row content, never inside a link (the Account trash button). */
  action?: ReactNode;
  /** A line under the row inside the same card (the Account "delete once finished" hint). */
  hint?: ReactNode;
  /**
   * A control beside the row link, a sibling of the link inside the same card, never inside it
   * (the `/history` "Compare" tick, Story 7.2).
   */
  control?: ReactNode;
};

/**
 * One analysis row (DESIGN.md list row), shared by Account (Story 5.6) and `/history` (Story 7.1):
 * the title "date · finding", the confidence band (word + bars) for a result with a band, and the
 * clip meta "clip in swing library" / "clip deleted". Every value comes from the server row; this
 * only maps `status` to copy. With `href` the whole row (min 56px tall, full width) is one link
 * with a chevron and holds no other interactive element (an optional `control` sits beside the
 * link, outside it); otherwise an optional `action` sits at the end of the row.
 */
export function AnalysisRow({ row, href, action, hint, control }: AnalysisRowProps) {
  const link =
    href !== undefined ? (
      <Link
        href={href}
        data-slot="analysis-link"
        className="flex min-h-14 min-w-0 flex-1 items-center gap-3 rounded-sm px-3 py-[5px] text-ink"
      >
        <RowContent row={row} />
        <ChevronRight aria-hidden="true" className="size-4 shrink-0 text-ink-2" />
      </Link>
    ) : null;
  return (
    <div
      data-slot="analysis-row"
      data-status={row.status}
      className="flex flex-col rounded-sm border border-hairline bg-card"
    >
      {link !== null && control !== undefined ? (
        <div data-slot="analysis-row-line" className="flex min-w-0 items-center">
          {link}
          <div data-slot="analysis-row-control" className="shrink-0 border-l border-hairline px-3">
            {control}
          </div>
        </div>
      ) : link !== null ? (
        link
      ) : (
        <div className={action ? "flex min-h-14 items-center gap-3 py-[5px] pl-3" : "flex min-h-14 items-center px-3 py-[5px]"}>
          <RowContent row={row} />
          {action}
        </div>
      )}
      {hint}
    </div>
  );
}

/** Dashed placeholder rows in the final row layout while the list loads (UX-DR45): never a spinner. */
export function AnalysisRowPlaceholders({ count = 3 }: { count?: number }) {
  return (
    <ul aria-busy="true" data-slot="analyses-loading" className="flex flex-col gap-3">
      {Array.from({ length: count }, (_, i) => (
        <li key={i} className="flex min-h-14 items-center gap-3 px-3 py-[5px]">
          <span className="flex flex-1 flex-col gap-1.5">
            <Placeholder className="h-[18px] w-full max-w-[200px] rounded-bar" />
            <Placeholder className="h-[16px] w-full max-w-[140px] rounded-bar" />
          </span>
        </li>
      ))}
    </ul>
  );
}
