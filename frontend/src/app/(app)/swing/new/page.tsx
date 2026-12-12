// `/swing/new` (Story 3.6): the landing after sign-in and sign-up, behind sign-in (the `(app)`
// group), inside the app shell. The upload slice's New swing view sends one clip and, on `201`,
// replaces the URL with `/swing/{analysisId}`.
import type { Metadata } from "next";

import { NewSwing } from "@/modules/upload";

export const metadata: Metadata = { title: "New swing · AIcoach" };

// Every page under `(app)` sets this: the sign-in guard in `(app)/layout.tsx` keeps the page out of
// the server-rendered shell, which Next's dev-only instant-navigation check would report as an error.
export const instant = false;

export default function NewSwingPage() {
  return <NewSwing />;
}
