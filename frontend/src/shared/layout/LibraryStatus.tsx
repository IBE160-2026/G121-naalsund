import Link from "next/link";

import { cn } from "@/lib/utils";

export const LIBRARY_STATUS_COPY = {
  inLibrary: "In your swing library ›",
  clipDeleted: "Clip deleted",
} as const;

/** The clip detail page of a library clip (Epic 5 builds it; the link may exist before). */
export const libraryClipHref = (clipId: string) => `/library/${clipId}`;

/**
 * The library status in a result or rejection header (DESIGN.md Library status, Story 4.7): plain
 * `label` text in ink 2 with a chevron, no pill and no border, the whole line a link to the clip
 * detail with a 44px hit area. A deleted clip (`clipId` null) reads "Clip deleted" as plain text.
 * It replaces the removed save button: there is never a save control and never the word "Saved".
 */
export function LibraryStatus({ clipId, className }: { clipId: string | null; className?: string }) {
  if (clipId === null) {
    return (
      <p data-slot="library-status" data-state="deleted" className={cn("type-label text-ink-2", className)}>
        {LIBRARY_STATUS_COPY.clipDeleted}
      </p>
    );
  }
  return (
    <Link
      href={libraryClipHref(clipId)}
      data-slot="library-status"
      data-state="in-library"
      className={cn(
        "inline-flex min-h-11 items-center type-label whitespace-nowrap text-ink-2 underline-offset-2 hover:underline",
        className,
      )}
    >
      {LIBRARY_STATUS_COPY.inLibrary}
    </Link>
  );
}
