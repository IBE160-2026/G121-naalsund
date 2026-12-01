"use client";

import { useQuery } from "@tanstack/react-query";

import { apiGet } from "./client";
import { queryKeys } from "./queryKeys";

/** Public runtime config from `GET /api/config` (`mock_mode`, `consent`). */
export function useConfig() {
  return useQuery({
    queryKey: queryKeys.config,
    queryFn: ({ signal }) => apiGet("/api/config", { signal }),
    staleTime: Infinity,
  });
}
