"use client";

import { Trash2 } from "lucide-react";
import Link from "next/link";
import { type MouseEvent, useId, useRef, useState } from "react";

import { type AnalysisListRow, isSignedOutError, useAnalyses, useConfig, useDeleteAnalysis } from "@/shared/api";
import { AnalysisRow, AnalysisRowPlaceholders, DeleteAnalysisSheet, LoadFailed } from "@/shared/ui";

import { ACCOUNT_COPY as COPY, HISTORY_HREF } from "./copy";

const inProgress = (row: AnalysisListRow) => row.status === "queued" || row.status === "running";

type AccountAnalysisRowProps = {
  row: AnalysisListRow;
  onDelete: (row: AnalysisListRow, opener: HTMLButtonElement) => void;
};

/**
 * One account analysis row: the shared analysis row (not a link, no chevron) ending in a 44×44
 * ink-2 trash button. While the analysis runs the trash is `aria-disabled` (still focusable), does
 * nothing, and is described by the meta line under it.
 */
function AccountAnalysisRow({ row, onDelete }: AccountAnalysisRowProps) {
  const hintId = useId();
  const busy = inProgress(row);
  const onClick = (event: MouseEvent<HTMLButtonElement>) => {
    if (busy) return;
    onDelete(row, event.currentTarget);
  };
  return (
    <AnalysisRow
      row={row}
      action={
        <button
          type="button"
          data-slot="analysis-delete"
          aria-label={COPY.deleteAnalysis}
          aria-disabled={busy ? "true" : undefined}
          aria-describedby={busy ? hintId : undefined}
          onClick={onClick}
          className="mr-1 inline-flex size-11 shrink-0 cursor-pointer items-center justify-center rounded-full text-ink-2 aria-disabled:cursor-not-allowed"
        >
          <Trash2 aria-hidden="true" className="size-5" />
        </button>
      }
      hint={
        busy ? (
          <p id={hintId} data-slot="analysis-delete-hint" className="px-3 pb-2 type-meta text-ink-2">
            {COPY.deleteWhileAnalysing}
          </p>
        ) : null
      }
    />
  );
}

/**
 * "See all n analyses" (UX-DR40, Story 7.1): only when `/api/config` says `history_enabled: true`
 * (anything else is off) and `/api/me` counts at least one analysis. The count is `analyses_count`,
 * never the number of rows.
 */
function SeeAllLink({ count }: { count: number }) {
  const config = useConfig();
  if (config.data?.history_enabled !== true || count <= 0) return null;
  return (
    <Link
      href={HISTORY_HREF}
      data-slot="see-all-analyses"
      className="inline-flex min-h-11 items-center self-start type-body text-ink underline underline-offset-2"
    >
      {COPY.seeAllAnalyses(count)}
    </Link>
  );
}

/**
 * "Your analyses" on `/account` (Story 5.6, UX-DR40): every analysis of the player from
 * `GET /api/analyses`, newest first, each deletable through the shared delete-analysis sheet.
 * Dashed placeholders while loading (never a spinner), the shared load-failure line, and
 * "No analyses yet." when there are none. Under the list, "See all n analyses" when history is on.
 */
type YourAnalysesProps = {
  /** `/api/me` `analyses_count` (the page's own query): the n in "See all n analyses". */
  analysesCount: number;
};

export function YourAnalyses({ analysesCount }: YourAnalysesProps) {
  const analyses = useAnalyses();
  const rows = analyses.data?.rows;
  const deletion = useDeleteAnalysis();
  const [target, setTarget] = useState<AnalysisListRow | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const opener = useRef<HTMLButtonElement | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const headingId = useId();

  const openSheet = (row: AnalysisListRow, button: HTMLButtonElement) => {
    opener.current = button;
    deletion.reset();
    setTarget(row);
    setSheetOpen(true);
  };
  const onOpenChange = (next: boolean) => {
    if (!next && deletion.busy) return;
    setSheetOpen(next);
  };
  const onConfirm = () => {
    if (target === null || deletion.busy) return;
    deletion.deleteAnalysis({ analysisId: target.analysis_id }, () => setSheetOpen(false));
  };
  // Back to the trash button when it is still there; when the row left the list, to the section heading.
  const finalFocus = () => (opener.current?.isConnected ? opener.current : heading.current);

  let body;
  if (rows !== undefined && rows.length === 0) {
    body = <p className="type-body text-ink-2">{COPY.analysesEmpty}</p>;
  } else if (rows !== undefined) {
    body = (
      <ul data-slot="analyses-list" className="flex flex-col gap-3">
        {rows.map((row) => (
          <li key={row.analysis_id}>
            <AccountAnalysisRow row={row} onDelete={openSheet} />
          </li>
        ))}
      </ul>
    );
  } else if (analyses.isError && !isSignedOutError(analyses.error)) {
    body = <LoadFailed onRetry={() => void analyses.refetch()} />;
  } else {
    body = <AnalysisRowPlaceholders />;
  }

  return (
    <section data-slot="your-analyses" aria-labelledby={headingId} className="flex flex-col gap-3">
      <h2 id={headingId} ref={heading} tabIndex={-1} className="type-card-title-sm text-ink">
        {COPY.analysesTitle}
      </h2>
      {body}
      {rows !== undefined ? <SeeAllLink count={analysesCount} /> : null}
      <DeleteAnalysisSheet
        open={sheetOpen}
        onOpenChange={onOpenChange}
        busy={deletion.busy}
        failed={deletion.failed}
        onConfirm={onConfirm}
        finalFocus={finalFocus}
      />
    </section>
  );
}
