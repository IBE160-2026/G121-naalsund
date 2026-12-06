// `/library/{clipId}`: rewatch one swing clip (Story 5.4), behind sign-in inside the app shell. A
// malformed ID is the not-found view before any fetch (the backend would answer 422).
import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { ClipDetail } from "@/modules/library";

type Params = { params: Promise<{ clipId: string }> };

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export const metadata: Metadata = { title: "Swing clip · AIcoach" };

// Every page under `(app)` sets this (see `(app)/layout.tsx`).
export const instant = false;

export default async function ClipRoute({ params }: Params) {
  const { clipId } = await params;
  if (!UUID.test(clipId)) notFound();
  return <ClipDetail clipId={clipId.toLowerCase()} />;
}
