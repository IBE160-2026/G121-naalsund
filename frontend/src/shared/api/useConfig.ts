"use client";

import { useQuery } from "@tanstack/react-query";

import { apiGet } from "./client";
import { queryKeys } from "./queryKeys";

/**
 * Public runtime config from `GET /api/config` (`mock_mode`, `chat_enabled`, `history_enabled`, `consent`, `guide_steps`,
 * `upload`). `chat_enabled` is `FEATURE_CHAT`: a result shows the disabled composer only when it is
 * `true` (Story 4.10). `history_enabled` is `FEATURE_HISTORY`: anything but `true` means off (Story 7.1).
 */
export function useConfig() {
  return useQuery({
    queryKey: queryKeys.config,
    queryFn: ({ signal }) => apiGet("/api/config", { signal }),
    staleTime: Infinity,
  });
}
