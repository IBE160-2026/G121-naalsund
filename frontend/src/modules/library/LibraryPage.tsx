"use client";

import Link from "next/link";
import { useRef, useState } from "react";

import { cn } from "@/lib/utils";
import { type LibraryRow, isSignedOutError, useDeleteAnalysis } from "@/shared/api";
import { NEW_SWING_HREF, PageHeader } from "@/shared/layout";
import { DeleteAnalysisSheet, LoadFailed, Placeholder, buttonVariants } from "@/shared/ui";

import { LIBRARY_COPY as COPY } from "./copy";
import { DeleteClipSheet } from "./DeleteClipSheet";
import { LibraryRowCard } from "./LibraryRow";
import { useDeleteClip } from "./useDeleteClip";
import { useLibrary } from "./useLibrary";

const PLACEHOLDER_ROWS = 3;

/**
 * `/library` (UX-DR38, UX-DR45): every clip the player sent, newest first, plus analyses whose clip
 * was deleted. Dashed placeholders in the row layout while loading (never a spinner), the shared
 * load-failure line, and an empty state with "New swing". Never a save control or "Saved".
 * One delete-clip sheet for the whole list, opened from a clip row's trash button (Story 5.5), and
 * one shared delete-analysis sheet, opened from a clip-deleted row's trash button (Story 5.6); only
 * one is open at a time.
 */
export function LibraryPage() {
  const library = useLibrary();
  const rows = library.data?.rows;
  const deletion = useDeleteClip();
  const analysisDeletion = useDeleteAnalysis();
  const [target, setTarget] = useState<LibraryRow | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [analysisSheetOpen, setAnalysisSheetOpen] = useState(false);
  const opener = useRef<HTMLButtonElement | null>(null);
  const heading = useRef<HTMLDivElement>(null);

  const openSheet = (row: LibraryRow, button: HTMLButtonElement) => {
    opener.current = button;
    setTarget(row);
    if (row.clip_id === null) {
      analysisDeletion.reset();
      setSheetOpen(false);
      setAnalysisSheetOpen(true);
    } else {
      deletion.reset();
      setAnalysisSheetOpen(false);
      setSheetOpen(true);
    }
  };
  const onDelete = (keepAnalysis: boolean) => {
    if (target === null || target.clip_id === null || deletion.busy) return;
    deletion.deleteClip({ clipId: target.clip_id, analysisId: target.analysis_id, keepAnalysis }, () =>
      setSheetOpen(false),
    );
  };
  const onDeleteAnalysis = () => {
    if (target === null || target.analysis_id === null || analysisDeletion.busy) return;
    analysisDeletion.deleteAnalysis({ analysisId: target.analysis_id }, () => setAnalysisSheetOpen(false));
  };
  // Back to the trash button when it is still there; when the row left the list (or lost its
  // trash), to the page heading rather than <body>.
  const finalFocus = () => {
    if (opener.current?.isConnected) return opener.current;
    const h1 = heading.current?.querySelector("h1") ?? null;
    if (h1 !== null && !h1.hasAttribute("tabindex")) h1.setAttribute("tabindex", "-1");
    return h1;
  };

  let body;
  if (rows !== undefined && rows.length === 0) {
    body = (
      <div data-slot="library-empty" className="flex flex-col items-start gap-4">
        <p className="type-body text-ink-2">{COPY.empty}</p>
        <Link href={NEW_SWING_HREF} className={cn(buttonVariants({ variant: "dark" }), "w-full md:w-auto")}>
          {COPY.newSwing}
        </Link>
      </div>
    );
  } else if (rows !== undefined) {
    body = (
      <ul data-slot="library-list" className="flex flex-col gap-3">
        {rows.map((row) => (
          <li key={row.row_id}>
            <LibraryRowCard row={row} onDelete={openSheet} />
          </li>
        ))}
      </ul>
    );
  } else if (library.isError && !isSignedOutError(library.error)) {
    body = <LoadFailed onRetry={() => void library.refetch()} />;
  } else {
    body = (
      <ul aria-busy="true" data-slot="library-loading" className="flex flex-col gap-3">
        {Array.from({ length: PLACEHOLDER_ROWS }, (_, i) => (
          <li key={i} className="flex min-h-14 items-center gap-3 px-3 py-[5px]">
            <Placeholder className="size-[46px] shrink-0 rounded-thumb px-0" />
            <span className="flex flex-1 flex-col gap-1.5">
              <Placeholder className="h-[18px] w-full max-w-[120px] rounded-bar" />
              <Placeholder className="h-[16px] w-full max-w-[180px] rounded-bar" />
            </span>
          </li>
        ))}
      </ul>
    );
  }

  return (
    <div className="flex flex-1 flex-col gap-6">
      <div ref={heading} className="contents">
        <PageHeader title={COPY.title} meta={rows !== undefined && rows.length > 0 ? COPY.meta(rows.length) : undefined} />
      </div>
      {body}
      <DeleteClipSheet
        open={sheetOpen}
        onOpenChange={setSheetOpen}
        hasAnalysis={target?.analysis_id != null}
        busy={deletion.busy}
        failed={deletion.failed}
        onDelete={onDelete}
        finalFocus={finalFocus}
      />
      <DeleteAnalysisSheet
        open={analysisSheetOpen}
        onOpenChange={setAnalysisSheetOpen}
        busy={analysisDeletion.busy}
        failed={analysisDeletion.failed}
        onConfirm={onDeleteAnalysis}
        finalFocus={finalFocus}
      />
    </div>
  );
}
