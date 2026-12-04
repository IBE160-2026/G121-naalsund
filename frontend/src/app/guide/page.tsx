import type { Metadata } from "next";

import { GuideOverview } from "@/modules/guide";

export const metadata: Metadata = { title: "Filming guide · AIcoach" };

export default function GuidePage() {
  return <GuideOverview />;
}
