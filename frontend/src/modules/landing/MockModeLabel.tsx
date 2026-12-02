"use client";

import { useConfig } from "@/shared/api";

import { CLOSING_COPY } from "./copy";

/** "Mock mode" in the closing band when `/api/config` says so (D1.6); nothing otherwise. */
export function MockModeLabel() {
  const { data } = useConfig();
  if (!data?.mock_mode) return null;
  return <p className="type-meta text-ink-on-dark-2">{CLOSING_COPY.mockMode}</p>;
}
