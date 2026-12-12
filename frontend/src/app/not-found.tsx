import type { Metadata } from "next";

import { NotFoundView } from "@/shared/layout";

export const metadata: Metadata = { title: "Not found · AIcoach" };

/** Any unknown URL, or a later slice's `notFoundOnApi404`: the shared view with HTTP 404 (FR-2). */
export default function NotFound() {
  return <NotFoundView />;
}
