// The protected route group (AR-28): every page under `(app)` renders only for a signed-in player.
// Signed out, the guard's `/api/me` answers 401 and the fetch client's handler goes to
// `/signin?next=…`. Story 1.6 adds the app shell here.
import type { ReactNode } from "react";

import { RequireSignIn } from "@/modules/identity";

// The guard shows placeholders, not the page, until `/api/me` answers in the browser, so the page
// segment is never part of the server-rendered shell. The group and every page under it set
// `instant = false` to opt out of Next's dev-only instant-navigation check (it validates each page).
export const instant = false;

export default function AppLayout({ children }: { children: ReactNode }) {
  return <RequireSignIn>{children}</RequireSignIn>;
}
