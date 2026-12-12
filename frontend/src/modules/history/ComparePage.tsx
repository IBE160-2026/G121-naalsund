"use client";

import Link from "next/link";
import { notFound, useSearchParams } from "next/navigation";

import { ApiError, type CompareOut, type CompareSide, isSignedOutError, useConfig } from "@/shared/api";
import { MeasurementValue } from "@/shared/evidence";
import { PageHeader, notFoundOnApi404 } from "@/shared/layout";
import { ANALYSIS_ROW_COPY, AnalysisRowPlaceholders, InlineMessage, LoadFailed, analysisDate } from "@/shared/ui";

import { COMPARE_COPY as COPY } from "./copy";
import { useCompare } from "./useCompare";

const HISTORY_HREF = "/history";

/** Two equal columns that stay side by side down to 375px; each column may shrink and wraps its text. */
const COLUMNS = "grid grid-cols-2 gap-3";

/** "9 Nov · Early extension": a side's header text, also read before each of its values. */
const sideTitle = (side: CompareSide) => ANALYSIS_ROW_COPY.title(analysisDate(side.created_at), side.main_finding_label);

function SideHeader({ side }: { side: CompareSide }) {
  return (
    <div data-slot="compare-side" className="flex min-w-0 flex-col gap-0.5">
      <Link
        href={`/swing/${side.analysis_id}`}
        className="inline-flex min-h-11 min-w-0 items-center type-row-title break-words text-ink underline underline-offset-2"
      >
        {sideTitle(side)}
      </Link>
      {side.clip_deleted ? <span className="type-meta text-ink-2">{ANALYSIS_ROW_COPY.clipDeleted}</span> : null}
    </div>
  );
}

function Comparison({ data }: { data: CompareOut }) {
  return (
    <div className="flex flex-col gap-6">
      <div data-slot="compare-sides" className={COLUMNS}>
        <SideHeader side={data.older} />
        <SideHeader side={data.newer} />
      </div>
      {data.measurements.length === 0 ? (
        <p className="type-body text-ink-2">{COPY.noCommon}</p>
      ) : (
        <ul data-slot="compare-measurements" className="flex flex-col gap-3">
          {/* The server's order and values: nothing is formatted, computed or compared here. */}
          {data.measurements.map((m) => {
            const labelId = `compare-label-${m.key}`;
            const warningId = `compare-warning-${m.key}`;
            return (
              <li
                key={m.key}
                data-slot="compare-measurement"
                className="flex flex-col gap-3 rounded-sm border border-hairline bg-card p-3"
              >
                <p id={labelId} className="type-row-title break-words text-ink">{m.older.label}</p>
                <div
                  role="group"
                  aria-labelledby={labelId}
                  aria-describedby={m.bands_differ ? warningId : undefined}
                  className={COLUMNS}
                >
                  {/* A screen reader hears which analysis each value belongs to (the column header text). */}
                  <div data-slot="compare-cell" className="min-w-0">
                    <span className="sr-only">{sideTitle(data.older)}</span>
                    <MeasurementValue display={m.older.display} band={m.older.band} size="row" className="min-w-0 break-words" />
                  </div>
                  <div data-slot="compare-cell" className="min-w-0">
                    <span className="sr-only">{sideTitle(data.newer)}</span>
                    <MeasurementValue display={m.newer.display} band={m.newer.band} size="row" className="min-w-0 break-words" />
                  </div>
                </div>
                {/* Story 7.3: the server's `bands_differ`, used as given; the band words are the response's. */}
                {m.bands_differ ? (
                  <InlineMessage variant="warning" role={null} id={warningId} className="min-w-0 break-words">
                    {COPY.bandsDiffer(m.older.band, m.newer.band)}
                  </InlineMessage>
                ) : null}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

/** A 409/422 answer: one inline line (the envelope message, or the page copy for a bad URL) and a way back. */
function NotComparable({ error }: { error: ApiError }) {
  return (
    <div data-slot="compare-unavailable" className="flex flex-col items-start gap-3">
      <InlineMessage>{error.code === "validation_error" ? COPY.chooseTwo : error.message}</InlineMessage>
      <Link href={HISTORY_HREF} className="inline-flex min-h-11 items-center type-body text-ink underline underline-offset-2">
        {COPY.back}
      </Link>
    </div>
  );
}

function CompareBody() {
  const params = useSearchParams();
  const query = useCompare(params.get("a"), params.get("b"));
  const error = query.error;

  if (error) {
    notFoundOnApi404(error);
    if (error instanceof ApiError && error.status === 404 && error.code === "feature_disabled") notFound();
  }
  if (query.data !== undefined) return <Comparison data={query.data} />;
  if (error instanceof ApiError && (error.status === 409 || error.status === 422)) {
    return <NotComparable error={error} />;
  }
  if (query.isError && !isSignedOutError(error)) {
    return <LoadFailed onRetry={() => void query.refetch()} />;
  }
  return <AnalysisRowPlaceholders count={2} />;
}

/**
 * `/history/compare?a=…&b=…` (Story 7.2, FR-17): two of the player's analyses side by side, the
 * older on the left. Each side header links to its analysis; each measurement both share shows its
 * label once and both stored `display` values with their own band (word + bars). No delta, no
 * arrow, no score and no "better" claim. A row whose bands differ (the server's `bands_differ`,
 * Story 7.3) carries one inline warning that its value group references with `aria-describedby`.
 * Behind `FEATURE_HISTORY` like `/history`; a foreign or unknown ID is the not-found view; a
 * 409/422 is one inline line with a link back to `/history`.
 */
export function ComparePage() {
  const config = useConfig();

  let body;
  if (config.data !== undefined) {
    if (config.data.history_enabled !== true) notFound();
    body = <CompareBody />;
  } else if (config.isError && !isSignedOutError(config.error)) {
    body = <LoadFailed onRetry={() => void config.refetch()} />;
  } else {
    body = <AnalysisRowPlaceholders count={2} />;
  }

  return (
    <div className="flex min-w-0 flex-1 flex-col gap-6">
      <PageHeader title={COPY.title} backHref={HISTORY_HREF} />
      {body}
    </div>
  );
}
