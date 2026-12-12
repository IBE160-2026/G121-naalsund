import Link from "next/link";

export const NOT_FOUND_COPY = {
  title: "This analysis doesn't exist or isn't yours.",
  link: "Go to your swings",
} as const;

/** Where "Go to your swings" leads (Epic 5 builds `/library`). */
export const SWINGS_HREF = "/library";

/**
 * The one not-found view (FR-2, UX-DR45): the same words whether the thing does not exist or
 * belongs to someone else, and nothing from the request URL. A Server Component (no hooks), so
 * the root `not-found.tsx` adds no client code to every page.
 */
export function NotFoundView() {
  return (
    <main className="flex flex-1 justify-center bg-paper px-gutter-mobile py-7">
      <div className="flex w-full max-w-[640px] min-w-0 flex-col items-start gap-4">
        <h1 className="type-page-title text-ink">{NOT_FOUND_COPY.title}</h1>
        <Link
          href={SWINGS_HREF}
          className="inline-flex min-h-11 items-center type-body text-ink underline underline-offset-2"
        >
          {NOT_FOUND_COPY.link}
        </Link>
      </div>
    </main>
  );
}
