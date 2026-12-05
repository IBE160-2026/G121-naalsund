"use client";

import { useConfig } from "@/shared/api";
import { DisabledComposer } from "@/shared/conversation";

/**
 * Where the coach chat will go (Story 4.10): the disabled composer at the end of a result, only when
 * `/api/config` says `chat_enabled: true`. Chat cut, or the config not loaded yet → nothing at all.
 * Epic 6 replaces it with the live composer.
 */
export function ResultComposer() {
  const config = useConfig();
  if (config.data?.chat_enabled !== true) return null;
  return <DisabledComposer />;
}
