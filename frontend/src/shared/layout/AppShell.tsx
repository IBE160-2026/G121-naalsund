"use client";

import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { Sheet } from "@/shared/ui";

import { RailContent } from "./RailContent";
import { ShellHeaderProvider } from "./shellContext";
import { TOP_BAR_COPY, TopBar } from "./TopBar";

type AppShellProps = {
  children: ReactNode;
  /** Rail / menu recent-swings slot (Epic 5). */
  recentSwings: ReactNode;
  /** Top-bar right slot (the Evidence chip, later). */
  topBarRight: ReactNode;
  /** Third column at 1344px and wider (the Evidence panel, later); nothing while empty. */
  evidence: ReactNode;
};

/**
 * The signed-in app shell (UX-DR4, UX-DR5). Only `src/app/(app)/layout.tsx` fills its slots (AR-28);
 * `PublicOrShellFrame` (the public filming guide, signed in) renders it with every slot empty.
 * - 1344px and wider: rail (232px) · thread (640px content, 64px from the rail) · evidence (408px).
 * - 1024–1343px: rail · thread.
 * - 768–1023px: top bar with ≡ and the wordmark; the thread is full width, at most 640px.
 * - below 768px: top bar with ≡ or a back chevron, the page title and meta, and the right slot;
 *   one column with a 20px gutter; the content column fills the viewport height, so a page can put
 *   its actions at the end (the bottom third).
 * The shell owns the page's one `<main>`; the rail (or top bar) comes first in the DOM, so tab
 * order follows reading order. It shows only static links and the public `mock_mode`, so it
 * renders at once, while the sign-in guard inside `<main>` still loads.
 */
export function AppShell({ children, recentSwings, topBarRight, evidence }: AppShellProps) {
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);
  const [menuPath, setMenuPath] = useState(pathname);
  // Any navigation closes the menu (following one of its links, or the back button).
  if (menuPath !== pathname) {
    setMenuPath(pathname);
    setMenuOpen(false);
  }
  // The menu exists below 1024px only: widening the window closes it.
  useEffect(() => {
    if (!menuOpen || typeof window.matchMedia !== "function") return;
    const wide = window.matchMedia("(min-width: 1024px)");
    const close = () => {
      if (wide.matches) setMenuOpen(false);
    };
    wide.addEventListener("change", close);
    return () => wide.removeEventListener("change", close);
  }, [menuOpen]);

  return (
    <ShellHeaderProvider>
      <div data-slot="app-shell" className="flex min-h-dvh w-full flex-1 bg-paper">
        <div
          data-slot="rail"
          className="sticky top-0 hidden h-dvh w-rail-width shrink-0 overflow-y-auto border-r border-hairline bg-paper-2 px-6 py-6 lg:block"
        >
          <RailContent recentSwings={recentSwings} />
        </div>
        <div data-slot="shell-column" className="flex min-w-0 flex-1 flex-col">
          <TopBar className="lg:hidden" menuOpen={menuOpen} onMenu={() => setMenuOpen(true)} right={topBarRight} />
          <main className="flex flex-1 flex-col px-gutter-mobile pt-6 pb-7 md:px-8 lg:pt-7">
            <div
              data-slot="thread"
              className="mx-auto flex w-full max-w-thread-width min-w-0 flex-1 flex-col lg:mx-0"
            >
              {children}
            </div>
          </main>
        </div>
        {evidence ? (
          <aside
            data-slot="evidence"
            className="sticky top-0 hidden h-dvh w-evidence-width shrink-0 overflow-y-auto min-[1344px]:block"
          >
            {evidence}
          </aside>
        ) : null}
      </div>
      <Sheet open={menuOpen} onOpenChange={setMenuOpen} title={TOP_BAR_COPY.menu} hideTitle>
        <RailContent recentSwings={recentSwings} onNavigate={() => setMenuOpen(false)} />
      </Sheet>
    </ShellHeaderProvider>
  );
}
