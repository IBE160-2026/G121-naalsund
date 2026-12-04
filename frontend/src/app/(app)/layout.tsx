// The protected route group and the composition root for the app shell (AR-28): this is the only
// place that passes content into the shell's slots: the Evidence panel and the phone Evidence chip
// (shared components; each page registers its own Evidence model), recent swings later (Epic 5).
// The shell (static links, public config) renders at once; inside its `<main>` the sign-in guard
// shows placeholders until `/api/me` answers, and signed out the fetch client's handler goes to
// `/signin?next=…`.
import type { ReactNode } from "react";

import { RequireSignIn } from "@/modules/identity";
import { EvidenceChip, EvidencePanel, EvidenceProvider } from "@/shared/evidence";
import { AppShell } from "@/shared/layout";

// The guard shows placeholders, not the page, until `/api/me` answers in the browser, so the page
// segment is never part of the server-rendered shell. The group and every page under it set
// `instant = false` to opt out of Next's dev-only instant-navigation check (it validates each page).
export const instant = false;

export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <EvidenceProvider>
      <AppShell recentSwings={null} topBarRight={<EvidenceChip className="md:hidden" />} evidence={<EvidencePanel />}>
        <RequireSignIn>{children}</RequireSignIn>
      </AppShell>
    </EvidenceProvider>
  );
}
