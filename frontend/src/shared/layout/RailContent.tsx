"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";
import { useConfig } from "@/shared/api";
import { buttonVariants } from "@/shared/ui";

import { RailNavigateProvider } from "./shellContext";
import { Wordmark } from "./Wordmark";

export const RAIL_COPY = {
  nav: "Main",
  newSwing: "New swing",
  mockMode: "Mock mode",
} as const;

/** Where "New swing" leads, and the wordmark when there is no recent thread. */
export const NEW_SWING_HREF = "/swing/new";

export const RAIL_LINKS = [
  { href: "/library", label: "Swing library" },
  { href: "/guide", label: "Filming guide" },
  { href: "/account", label: "Account" },
] as const;

type RailContentProps = {
  /** The recent-swings slot (Epic 5); renders nothing when empty, with no heading. */
  recentSwings?: ReactNode;
  /** The wordmark's target: the newest thread (Story 5.3), else "New swing". */
  homeHref?: string;
  /** Called when a link is followed (the menu sheet closes itself). */
  onNavigate?: () => void;
  className?: string;
};

const current = (pathname: string | null, href: string) => (pathname === href ? "page" : undefined);

/**
 * The rail's content (UX-DR5, UX-DR6, UX-DR45), used by the desktop rail and the ≡ menu sheet:
 * the 24px wordmark (to `homeHref`), the dark "New swing" link, the recent-swings slot, the three page links (the
 * current one `aria-current="page"`) and a plain "Mock mode" footer when the backend is in mock mode.
 */
export function RailContent({ recentSwings, homeHref = NEW_SWING_HREF, onNavigate, className }: RailContentProps) {
  const pathname = usePathname();
  const mockMode = useConfig().data?.mock_mode === true;
  return (
    <nav aria-label={RAIL_COPY.nav} className={cn("flex min-h-full flex-col gap-6", className)}>
      <Link
        href={homeHref}
        aria-label="AIcoach"
        onClick={onNavigate}
        className="flex min-h-11 items-center self-start rounded-sm"
      >
        <Wordmark size="rail" />
      </Link>
      <Link
        href={NEW_SWING_HREF}
        aria-current={current(pathname, NEW_SWING_HREF)}
        onClick={onNavigate}
        className={cn(buttonVariants({ variant: "dark" }), "w-full")}
      >
        {RAIL_COPY.newSwing}
      </Link>
      <RailNavigateProvider onNavigate={onNavigate}>{recentSwings ?? null}</RailNavigateProvider>
      <ul className="flex flex-col">
        {RAIL_LINKS.map(({ href, label }) => (
          <li key={href}>
            <Link
              href={href}
              aria-current={current(pathname, href)}
              onClick={onNavigate}
              className="flex min-h-11 items-center rounded-sm px-3 type-body font-medium text-ink aria-[current=page]:bg-paper aria-[current=page]:font-semibold"
            >
              {label}
            </Link>
          </li>
        ))}
      </ul>
      {mockMode ? <p className="mt-auto px-3 type-meta text-ink-2">{RAIL_COPY.mockMode}</p> : null}
    </nav>
  );
}
