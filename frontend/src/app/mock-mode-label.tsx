"use client";

import { useConfig } from "@/shared/api";

/** Shows "Mock mode" when `/api/config` says so (end-to-end proof of the API contract). */
export function MockModeLabel() {
  const { data } = useConfig();
  if (!data?.mock_mode) return null;
  return <p className="type-meta text-ink-2">Mock mode</p>;
}
