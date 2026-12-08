// `/history/compare?a=…&b=…`: two analyses side by side (Story 7.2), behind sign-in inside the app
// shell and behind `FEATURE_HISTORY` (the page renders the not-found view when it is off).
import type { Metadata } from "next";
import { Suspense } from "react";

import { ComparePage } from "@/modules/history";
import { AnalysisRowPlaceholders } from "@/shared/ui";

export const metadata: Metadata = { title: "Compare analyses · AIcoach" };

// Every page under `(app)` sets this (see `(app)/layout.tsx`).
export const instant = false;

export default function CompareRoute() {
  // `useSearchParams` (for `a`/`b`) needs a Suspense boundary for the static build.
  return (
    <Suspense fallback={<AnalysisRowPlaceholders count={2} />}>
      <ComparePage />
    </Suspense>
  );
}
