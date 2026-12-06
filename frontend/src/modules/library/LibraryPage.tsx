"use client";

import Link from "next/link";

import { cn } from "@/lib/utils";
import { isSignedOutError } from "@/shared/api";
import { NEW_SWING_HREF, PageHeader } from "@/shared/layout";
import { LoadFailed, Placeholder, buttonVariants } from "@/shared/ui";

import { LIBRARY_COPY as COPY } from "./copy";
import { LibraryRowLink } from "./LibraryRow";
import { useLibrary } from "./useLibrary";

const PLACEHOLDER_ROWS = 3;

/**
 * `/library` (UX-DR38, UX-DR45): every clip the player sent, newest first, plus analyses whose clip
 * was deleted. Dashed placeholders in the row layout while loading (never a spinner), the shared
 * load-failure line, and an empty state with "New swing". Never a save control or "Saved".
 */
export function LibraryPage() {
  const library = useLibrary();
  const rows = library.data?.rows;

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
            <LibraryRowLink row={row} />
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
      <PageHeader title={COPY.title} meta={rows !== undefined && rows.length > 0 ? COPY.meta(rows.length) : undefined} />
      {body}
    </div>
  );
}
