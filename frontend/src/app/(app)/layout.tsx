// The protected route group and the composition root for the app shell (AR-28): this is the only
// place that passes slice content into the shell's slots (all empty until later epics fill them).
// The shell (static links, public config) renders at once; inside its `<main>` the sign-in guard
// shows placeholders until `/api/me` answers, and signed out the fetch client's handler goes to
// `/signin?next=…`.
import type { ReactNode } from "react";

import { RequireSignIn } from "@/modules/identity";
import { AppShell } from "@/shared/layout";

// The guard shows placeholders, not the page, until `/api/me` answers in the browser, so the page
// segment is never part of the server-rendered shell. The group and every page under it set
// `instant = false` to opt out of Next's dev-only instant-navigation check (it validates each page).
export const instant = false;

export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <AppShell recentSwings={null} topBarRight={null} evidence={null}>
      <RequireSignIn>{children}</RequireSignIn>
    </AppShell>
  );
}
