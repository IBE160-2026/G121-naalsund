"use client";

// The `(app)` group's slot composition (AR-28), next to the server layout: the shell with the rail's
// recent swings (library slice), the wordmark to the newest thread, and the Evidence chip and panel.
// A client component because the wordmark target comes from a hook.
import type { ReactNode } from "react";

import { RecentSwings, useNewestThreadHref } from "@/modules/library";
import { EvidenceChip, EvidencePanel } from "@/shared/evidence";
import { AppShell } from "@/shared/layout";

export function SignedInShell({ children }: { children: ReactNode }) {
  const newestThread = useNewestThreadHref();
  return (
    <AppShell
      recentSwings={<RecentSwings />}
      homeHref={newestThread ?? undefined}
      topBarRight={<EvidenceChip className="md:hidden" />}
      evidence={<EvidencePanel />}
    >
      {children}
    </AppShell>
  );
}
