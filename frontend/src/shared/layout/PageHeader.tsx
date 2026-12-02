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
  className?: string;
};

/**
 * The page header (UX-DR4): the page's `<h1>` in `page-title`, a meta line in ink-2 and one
 * action/status slot at the right, above a 1px hairline. It also tells the shell the page's title,
 * meta and back target, so the phone top bar can show them.
 */
export function PageHeader({ title, meta, backHref, action, className }: PageHeaderProps) {
  useRegisterShellHeader({ title, meta, backHref });
  return (
    <div data-slot="page-header" className={cn("flex items-start gap-4 border-b border-hairline pb-4", className)}>
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <h1 className="type-page-title text-ink">{title}</h1>
        {meta ? <p className="type-meta text-ink-2">{meta}</p> : null}
      </div>
      {action ? (
        <div data-slot="page-header-action" className="flex shrink-0 items-center">
          {action}
        </div>
      ) : null}
    </div>
  );
}
