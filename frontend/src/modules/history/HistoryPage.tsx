"use client";

import { notFound, useRouter } from "next/navigation";
import { useState } from "react";

import { type AnalysisListRow, isSignedOutError, useAnalyses, useConfig } from "@/shared/api";
import { PageHeader } from "@/shared/layout";
import { AnalysisRow, AnalysisRowPlaceholders, Button, Checkbox, LoadFailed, analysisDate } from "@/shared/ui";

import { HISTORY_COPY as COPY } from "./copy";

/** The analysis a history row opens (its result page, or "Clip deleted" there when the clip is gone). */
const analysisHref = (analysisId: string) => `/swing/${analysisId}`;

/** The compare page for two ticked analyses, in tick order (the server orders the sides). */
export const compareHref = (a: string, b: string) =>
  `/history/compare?${new URLSearchParams({ a, b }).toString()}`;

/** How many analyses are compared at once. */
const COMPARE_COUNT = 2;

function CompareTick({
  row,
  checked,
  disabled,
  onToggle,
}: {
  row: AnalysisListRow;
  checked: boolean;
  disabled: boolean;
  onToggle: () => void;
}) {
  return (
    <Checkbox
      label={COPY.compareTick}
      aria-label={COPY.compareTickName(analysisDate(row.created_at))}
      checked={checked}
      disabled={disabled}
      onChange={onToggle}
    />
  );
}

function HistoryList() {
  const router = useRouter();
  const analyses = useAnalyses();
  const rows = analyses.data?.rows;
  // Ticked analysis IDs in tick order, at most two; only rows still listed as a result count.
  const [ticked, setTicked] = useState<string[]>([]);
  const resultIds = new Set((rows ?? []).filter((r) => r.status === "result").map((r) => r.analysis_id));
  const selected = ticked.filter((id) => resultIds.has(id));
  const full = selected.length >= COMPARE_COUNT;
  const toggle = (id: string) =>
    setTicked((prev) => {
      const current = prev.filter((t) => resultIds.has(t));
      if (current.includes(id)) return current.filter((t) => t !== id);
      return current.length >= COMPARE_COUNT ? current : [...current, id];
    });

  if (rows !== undefined && rows.length === 0) {
    return <p className="type-body text-ink-2">{COPY.empty}</p>;
  }
  if (rows !== undefined) {
    // The server's order (newest first): never re-sorted or filtered here.
    return (
      <div className="flex flex-col gap-4">
        <Button
          variant="primary"
          disabled={selected.length !== COMPARE_COUNT}
          onClick={() => {
            if (selected.length === COMPARE_COUNT) router.push(compareHref(selected[0], selected[1]));
          }}
          className="w-full md:w-auto md:self-start"
        >
          {COPY.compareButton}
        </Button>
        <ul data-slot="history-list" className="flex flex-col gap-3">
          {rows.map((row) => {
            const checked = selected.includes(row.analysis_id);
            return (
              <li key={row.analysis_id}>
                <AnalysisRow
                  row={row}
                  href={analysisHref(row.analysis_id)}
                  control={
                    row.status === "result" ? (
                      <CompareTick
                        row={row}
                        checked={checked}
                        disabled={full && !checked}
                        onToggle={() => toggle(row.analysis_id)}
                      />
                    ) : undefined
                  }
                />
              </li>
            );
          })}
        </ul>
      </div>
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
 * the shared not-found view. Loading, failure and empty states as on Account. Story 7.2: a
 * "Compare" tick beside each `result` row (at most two; the others disable at two) and the primary
 * "Compare these two" above the list, enabled at exactly two, opening `/history/compare?a=&b=`.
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
