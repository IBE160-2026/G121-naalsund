"use client";

import { Trash2 } from "lucide-react";
import { type MouseEvent, useId, useRef, useState } from "react";

import { type AnalysisListRow, isSignedOutError, useDeleteAnalysis } from "@/shared/api";
import { DeleteAnalysisSheet, LoadFailed, Placeholder } from "@/shared/ui";

import { ACCOUNT_COPY as COPY } from "./copy";
import { useAnalyses } from "./useAnalyses";

const PLACEHOLDER_ROWS = 3;
const DAY_MONTH = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short" });
const DAY_MONTH_YEAR = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });

/** "9 Nov" in the browser's local time zone; "9 Nov 2025" when it is not the current year. */
export function analysisDate(iso: string, now: Date = new Date()): string {
  const date = new Date(iso);
  return date.getFullYear() === now.getFullYear() ? DAY_MONTH.format(date) : DAY_MONTH_YEAR.format(date);
}

const inProgress = (row: AnalysisListRow) => row.status === "queued" || row.status === "running";

/** The finding part of the row title, mapped straight from the server's status and label. */
function finding(row: AnalysisListRow): string | null {
  switch (row.status) {
    case "queued":
    case "running":
      return COPY.analysing;
    case "rejection":
      return COPY.cannotAnalyse;
    case "failed":
      return COPY.notAnalysed;
    case "result":
      return row.main_finding_label;
  }
}

type AnalysisRowProps = {
  row: AnalysisListRow;
  onDelete: (row: AnalysisListRow, opener: HTMLButtonElement) => void;
};

/**
 * One account analysis row (DESIGN.md list row): "date · finding" and the clip meta line, ending in
 * a 44×44 ink-2 trash button. Not a link, no chevron. While the analysis runs the trash is
 * `aria-disabled` (still focusable), does nothing, and is described by the meta line under it.
 */
function AnalysisRow({ row, onDelete }: AnalysisRowProps) {
  const hintId = useId();
  const busy = inProgress(row);
  const onClick = (event: MouseEvent<HTMLButtonElement>) => {
    if (busy) return;
    onDelete(row, event.currentTarget);
  };
  return (
    <div
      data-slot="analysis-row"
      data-status={row.status}
      className="flex flex-col rounded-sm border border-hairline bg-card"
    >
      <div className="flex min-h-14 items-center gap-3 py-[5px] pl-3">
        <span className="flex min-w-0 flex-1 flex-col gap-0.5">
          <span className="type-row-title break-words text-ink">
            {COPY.analysisRowTitle(analysisDate(row.created_at), finding(row))}
          </span>
          <span data-slot="analysis-clip" className="type-meta text-ink-2">
            {row.clip_id !== null ? COPY.clipInLibrary : COPY.clipDeleted}
          </span>
        </span>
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
      </div>
      {busy ? (
        <p id={hintId} data-slot="analysis-delete-hint" className="px-3 pb-2 type-meta text-ink-2">
          {COPY.deleteWhileAnalysing}
        </p>
      ) : null}
    </div>
  );
}

/**
 * "Your analyses" on `/account` (Story 5.6, UX-DR40): every analysis of the player from
 * `GET /api/analyses`, newest first, each deletable through the shared delete-analysis sheet.
 * Dashed placeholders while loading (never a spinner), the shared load-failure line, and
 * "No analyses yet." when there are none. No "See all n analyses" link.
 */
export function YourAnalyses() {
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
            <AnalysisRow row={row} onDelete={openSheet} />
          </li>
        ))}
      </ul>
    );
  } else if (analyses.isError && !isSignedOutError(analyses.error)) {
    body = <LoadFailed onRetry={() => void analyses.refetch()} />;
  } else {
    body = (
      <ul aria-busy="true" data-slot="analyses-loading" className="flex flex-col gap-3">
        {Array.from({ length: PLACEHOLDER_ROWS }, (_, i) => (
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

  return (
    <section data-slot="your-analyses" aria-labelledby={headingId} className="flex flex-col gap-3">
      <h2 id={headingId} ref={heading} tabIndex={-1} className="type-card-title-sm text-ink">
        {COPY.analysesTitle}
      </h2>
      {body}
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
