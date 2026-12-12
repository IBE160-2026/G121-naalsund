// `/history`: the player's analysis history (Story 7.1), behind sign-in inside the app shell and
// behind `FEATURE_HISTORY` (the page renders the not-found view when it is off).
import type { Metadata } from "next";

import { HistoryPage } from "@/modules/history";

export const metadata: Metadata = { title: "Your analyses · AIcoach" };

// Every page under `(app)` sets this (see `(app)/layout.tsx`).
export const instant = false;

export default function HistoryRoute() {
  return <HistoryPage />;
}
