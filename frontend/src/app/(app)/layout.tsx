// The protected route group and the composition root for the app shell (AR-28): this group is the
// only place that passes content into the shell's slots (through `SignedInShell`, a client component
// next to it): the rail's recent swings and the wordmark target (library slice, Story 5.3), the
// Evidence panel and the phone Evidence chip (shared components; each page registers its own
// Evidence model). The shell (static links, public config) renders at once; inside its `<main>` the
// sign-in guard shows placeholders until `/api/me` answers, and signed out the fetch client's
// handler goes to `/signin?next=…`. The rail asks for `/api/clips` only once `/api/me` has data.
import type { ReactNode } from "react";

import { RequireSignIn } from "@/modules/identity";
import { EvidenceProvider } from "@/shared/evidence";

import { SignedInShell } from "./SignedInShell";

// The guard shows placeholders, not the page, until `/api/me` answers in the browser, so the page
// segment is never part of the server-rendered shell. The group and every page under it set
// `instant = false` to opt out of Next's dev-only instant-navigation check (it validates each page).
export const instant = false;

export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <EvidenceProvider>
      <SignedInShell>
        <RequireSignIn>{children}</RequireSignIn>
      </SignedInShell>
    </EvidenceProvider>
  );
}
