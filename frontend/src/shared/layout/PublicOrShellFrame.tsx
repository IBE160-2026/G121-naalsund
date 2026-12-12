"use client";

import type { ReactNode } from "react";

import { useMe } from "@/shared/api";

import { AppShell } from "./AppShell";
import { LandingHeader, type LandingHeaderLink } from "./LandingHeader";

type PublicOrShellFrameProps = {
  children: ReactNode;
  /** The landing header's links for the signed-out variant. */
  links: readonly LandingHeaderLink[];
};

/**
 * The frame of a public page that a signed-in player also opens (the filming guide, UX-DR5,
 * UX-DR37). Signed out, while `/api/me` loads, or when it fails: the landing header and one
 * `<main>` (20px phone gutter, centred 640px column). Signed in: the app shell with every slot
 * empty. A 401 here never sends the visitor to sign in. A signed-in player sees the landing variant
 * for one round trip, never the reverse.
 */
export function PublicOrShellFrame({ children, links }: PublicOrShellFrameProps) {
  const me = useMe({ authRedirect: false });
  if (me.data) {
    return (
      <AppShell recentSwings={null} topBarRight={null} evidence={null}>
        {children}
      </AppShell>
    );
  }
  return (
    <>
      <LandingHeader links={links} className="mx-auto max-w-[1440px]" />
      <main className="flex flex-1 flex-col bg-paper px-gutter-mobile pt-6 pb-7 md:px-8">
        <div data-slot="public-column" className="mx-auto flex w-full max-w-thread-width min-w-0 flex-1 flex-col">
          {children}
        </div>
      </main>
    </>
  );
}
