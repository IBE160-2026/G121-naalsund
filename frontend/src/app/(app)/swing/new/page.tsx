// Placeholder for `/swing/new`: the landing after sign-in and sign-up, behind sign-in (the `(app)`
// group), inside the app shell. Epic 3's upload module replaces the "Drop zone" box.
import type { Metadata } from "next";

import { PageHeader } from "@/shared/layout";
import { Placeholder } from "@/shared/ui";

export const metadata: Metadata = { title: "New swing · AIcoach" };

// Every page under `(app)` sets this: the sign-in guard in `(app)/layout.tsx` keeps the page out of
// the server-rendered shell, which Next's dev-only instant-navigation check would report as an error.
export const instant = false;

export default function NewSwingPage() {
  return (
    <div className="flex flex-1 flex-col gap-6">
      <PageHeader title="New swing" />
      <Placeholder label="Drop zone" className="h-[240px] w-full max-w-[640px] rounded-lg" />
    </div>
  );
}
