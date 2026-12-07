"use client";

import { notFound } from "next/navigation";

import { isSignedOutError, useAnalyses, useConfig } from "@/shared/api";
import { PageHeader } from "@/shared/layout";
import { AnalysisRow, AnalysisRowPlaceholders, LoadFailed } from "@/shared/ui";

import { HISTORY_COPY as COPY } from "./copy";

/** The analysis a history row opens (its result page, or "Clip deleted" there when the clip is gone). */
const analysisHref = (analysisId: string) => `/swing/${analysisId}`;

function HistoryList() {
  const analyses = useAnalyses();
  const rows = analyses.data?.rows;

  if (rows !== undefined && rows.length === 0) {
    return <p className="type-body text-ink-2">{COPY.empty}</p>;
  }
  if (rows !== undefined) {
    // The server's order (newest first): never re-sorted or filtered here.
    return (
      <ul data-slot="history-list" className="flex flex-col gap-3">
        {rows.map((row) => (
          <li key={row.analysis_id}>
            <AnalysisRow row={row} href={analysisHref(row.analysis_id)} />
          </li>
        ))}
      </ul>
    );
  }
  if (analyses.isError && !isSignedOutError(analyses.error)) {
    return <LoadFailed onRetry={() => void analyses.refetch()} />;
  }
  return <AnalysisRowPlaceholders />;
}

/**
 * `/history` (Story 7.1, FR-16): every analysis of the player from `GET /api/analyses`, newest
 * first, each row one link to `/swing/[analysisId]`. Behind `FEATURE_HISTORY`: while `/api/config`
 * loads it shows the dashed placeholders; when `history_enabled` is anything but `true` it renders
 * the shared not-found view. Loading, failure and empty states as on Account.
 */
export function HistoryPage() {
  const config = useConfig();

  let body;
  if (config.data !== undefined) {
    if (config.data.history_enabled !== true) notFound();
    body = <HistoryList />;
  } else if (config.isError && !isSignedOutError(config.error)) {
    body = <LoadFailed onRetry={() => void config.refetch()} />;
  } else {
    body = <AnalysisRowPlaceholders />;
  }

  return (
    <div className="flex flex-1 flex-col gap-6">
      <PageHeader title={COPY.title} />
      {body}
    </div>
  );
}
