"use client";

import { ChevronLeft, Menu } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import { LibraryStatus } from "./LibraryStatus";
import { NEW_SWING_HREF } from "./RailContent";
import { useShellHeader } from "./shellContext";
import { Wordmark } from "./Wordmark";

export const TOP_BAR_COPY = {
  menu: "Menu",
  back: "Back",
} as const;

type TopBarProps = {
  menuOpen: boolean;
  onMenu: () => void;
  /** The right slot (the Evidence chip, from a later slice). */
  right?: ReactNode;
  /** The wordmark's target (the newest thread, else "New swing"). */
  homeHref?: string;
  className?: string;
};

const ICON_BUTTON = "-ml-2 inline-flex size-11 shrink-0 items-center justify-center rounded-full text-ink";

/**
 * The top bar below 1024px (UX-DR4, UX-DR5): ≡ (or a back chevron when the page declares a back
 * target), then on a phone the page's title (`page-title-mobile`) with its meta under it as plain
 * text and, when the page declares one, its library status (Story 4.11), and the right slot. Title
 * and meta wrap rather than truncate, so 200% text loses nothing. From 768px it shows the wordmark
 * instead of the title, since the page header below is then wide enough.
 */
export function TopBar({ menuOpen, onMenu, right, homeHref = NEW_SWING_HREF, className }: TopBarProps) {
  const header = useShellHeader();
  return (
    <header
      data-slot="top-bar"
      className={cn("flex min-h-14 items-center gap-2 border-b border-hairline bg-paper px-gutter-mobile md:px-8", className)}
    >
      {header?.backHref ? (
        <Link href={header.backHref} aria-label={TOP_BAR_COPY.back} className={ICON_BUTTON}>
          <ChevronLeft aria-hidden="true" className="size-6" />
        </Link>
      ) : (
        <button
          type="button"
          aria-label={TOP_BAR_COPY.menu}
          aria-expanded={menuOpen}
          aria-haspopup="dialog"
          onClick={onMenu}
          className={cn(ICON_BUTTON, "cursor-pointer")}
        >
          <Menu aria-hidden="true" className="size-6" />
        </button>
      )}
      <Link href={homeHref} aria-label="AIcoach" className="hidden min-h-11 items-center md:flex">
        <Wordmark size="rail" />
      </Link>
      {header ? (
        <div data-slot="top-bar-title" className="flex min-w-0 flex-1 flex-col py-2 md:hidden">
          <p className="type-page-title-mobile break-words text-ink">{header.title}</p>
          {header.meta ? <p className="type-meta break-words text-ink-2">{header.meta}</p> : null}
          {header.library ? <LibraryStatus clipId={header.library.clipId} className="self-start whitespace-normal" /> : null}
        </div>
      ) : (
        <div className="flex-1 md:hidden" />
      )}
      <div data-slot="top-bar-right" className="ml-auto flex shrink-0 items-center">
        {right ?? null}
      </div>
    </header>
  );
}
