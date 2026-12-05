"use client";

import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import { useRegisterShellHeader } from "./shellContext";

type PageHeaderProps = {
  /** The page's one `<h1>`; the phone top bar shows it too. */
  title: string;
  /** One meta line under the title. */
  meta?: string;
  /** Back target: the top bar shows a back chevron to it instead of ≡. */
  backHref?: string;
  /** One action or status at the right. */
  action?: ReactNode;
  /** The library status the phone top bar shows under the meta (Story 4.11); absent = none. */
  library?: { clipId: string | null };
  /**
   * Below 768px the top bar is the page's header (Story 4.11): the `<h1>` stays for screen readers
   * only, and the meta, the action and the hairline are not rendered there (no empty gap). Opt-in.
   */
  phoneCompact?: boolean;
  className?: string;
};

/**
 * The page header (UX-DR4): the page's `<h1>` in `page-title`, a meta line in ink-2 and one
 * action/status slot at the right, above a 1px hairline. It also tells the shell the page's title,
 * meta, back target and library status, so the phone top bar can show them.
 */
export function PageHeader({ title, meta, backHref, action, library, phoneCompact = false, className }: PageHeaderProps) {
  useRegisterShellHeader({ title, meta, backHref, library });
  return (
    <div
      data-slot="page-header"
      data-compact={phoneCompact ? "phone" : undefined}
      className={cn(
        "flex items-start gap-4 border-b border-hairline pb-4",
        // `contents`: the box (and with it the hairline and the column gap above the next block) is
        // gone below md; the sr-only h1 is absolutely positioned, so it takes no space either.
        phoneCompact && "max-md:contents",
        className,
      )}
    >
      <div data-slot="page-header-text" className={cn("flex min-w-0 flex-1 flex-col gap-1", phoneCompact && "max-md:contents")}>
        <h1 className={cn("type-page-title text-ink", phoneCompact && "max-md:sr-only")}>{title}</h1>
        {meta ? <p className={cn("type-meta text-ink-2", phoneCompact && "max-md:hidden")}>{meta}</p> : null}
      </div>
      {action ? (
        <div
          data-slot="page-header-action"
          className={cn("flex shrink-0 items-center", phoneCompact && "max-md:hidden")}
        >
          {action}
        </div>
      ) : null}
    </div>
  );
}
