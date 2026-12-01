// Placeholder for `/swing/new` (Story 1.4): the landing after sign-up. Epic 3's upload module
// replaces the "Drop zone" box; Story 1.5 puts the route behind sign-in.
import type { Metadata } from "next";

import { Placeholder } from "@/shared/ui";

export const metadata: Metadata = { title: "New swing · AIcoach" };

export default function NewSwingPage() {
  return (
    <main className="flex flex-1 flex-col gap-6 bg-paper px-gutter-mobile py-7">
      <h1 className="type-page-title text-ink">New swing</h1>
      <Placeholder label="Drop zone" className="h-[240px] w-full max-w-[640px] rounded-lg" />
    </main>
  );
}
