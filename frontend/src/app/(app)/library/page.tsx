// `/library`: the player's swing library (Story 5.2), behind sign-in inside the app shell.
import type { Metadata } from "next";

import { LibraryPage } from "@/modules/library";

export const metadata: Metadata = { title: "Swing library · AIcoach" };

// Every page under `(app)` sets this (see `(app)/layout.tsx`).
export const instant = false;

export default function LibraryRoute() {
  return <LibraryPage />;
}
