import Link from "next/link";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import { Wordmark } from "./Wordmark";

export type LandingHeaderLink = {
  href: string;
  label: string;
  /** `primary` = the clay pill ("Create account"); `link` (default) = plain text link. */
  variant?: "link" | "primary";
  /** Hide below 768px so the header fits a 390px phone (the in-page anchors). */
  desktopOnly?: boolean;
};

export const LANDING_HEADER_COPY = { nav: "Main", home: "AIcoach" } as const;

/** The landing's four header items (UX-DR5). Epic 3's public filming guide may pass its own. */
export const LANDING_HEADER_LINKS: readonly LandingHeaderLink[] = [
  { href: "#how-it-works", label: "How it works", desktopOnly: true },
  { href: "#when-it-says-no", label: "When it says no", desktopOnly: true },
  { href: "/signin", label: "Sign in" },
  { href: "/signup", label: "Create account", variant: "primary" },
];

type LandingHeaderProps = {
  /** The nav items, in order; defaults to the landing's four. */
  links?: readonly LandingHeaderLink[];
  /** Optional extra content after the nav (e.g. a page-specific action). */
  end?: ReactNode;
  className?: string;
};

const LINK_CLASS = "inline-flex min-h-11 items-center rounded-sm px-2 type-button text-ink";
const PRIMARY_CLASS = "inline-flex h-11 items-center rounded-full bg-clay px-4 type-button text-on-clay";

/**
 * The public pages' header (landing, later the public filming guide): the wordmark linking home,
 * then a `<nav aria-label="Main">` of links. Every item has a hit area of at least 44px. A Server
 * Component: no hooks, so a static page stays static.
 */
export function LandingHeader({ links = LANDING_HEADER_LINKS, end, className }: LandingHeaderProps) {
  return (
    <header
      data-slot="landing-header"
      className={cn(
        "flex w-full flex-wrap items-center justify-between gap-3 px-gutter-mobile py-3 md:px-7 md:py-5 lg:px-[80px]",
        className,
      )}
    >
      <Link
        href="/"
        aria-label={LANDING_HEADER_COPY.home}
        className="flex min-h-11 shrink-0 items-center rounded-sm"
      >
        <Wordmark size="rail" />
      </Link>
      <nav aria-label={LANDING_HEADER_COPY.nav}>
        <ul className="flex flex-wrap items-center justify-end gap-1 md:gap-4">
          {links.map(({ href, label, variant = "link", desktopOnly }) => (
            <li key={`${href}-${label}`} className={cn(desktopOnly && "hidden md:block")}>
              <Link
                href={href}
                className={cn(variant === "primary" ? PRIMARY_CLASS : LINK_CLASS, "whitespace-nowrap")}
              >
                {label}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      {end ?? null}
    </header>
  );
}
