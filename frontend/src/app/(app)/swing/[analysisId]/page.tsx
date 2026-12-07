// `/swing/{analysisId}`: one swing's thread (Story 3.5) with the coach chat (Story 6.5), behind
// sign-in inside the app shell. A malformed ID is the not-found view before any fetch (the backend
// would answer 422).
import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { SwingWithChat } from "./SwingWithChat";

type Params = { params: Promise<{ analysisId: string }> };

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export const metadata: Metadata = { title: "Swing · AIcoach" };

// Every page under `(app)` sets this (see `(app)/layout.tsx`).
export const instant = false;

export default async function SwingRoute({ params }: Params) {
  const { analysisId } = await params;
  if (!UUID.test(analysisId)) notFound();
  return <SwingWithChat analysisId={analysisId.toLowerCase()} />;
}
