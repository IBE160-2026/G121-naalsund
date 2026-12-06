"use client";

import { useQuery } from "@tanstack/react-query";

import { type LibraryRow, apiGet, queryKeys } from "@/shared/api";

/** Poll about once a second while the clip's playback copy is being made; never otherwise. */
export const CLIP_POLL_MS = 1000;

export function clipPollInterval(data: LibraryRow | undefined): number | false {
  return data?.playback_state === "pending" ? CLIP_POLL_MS : false;
}

/** One clip's library row from `GET /api/clips/{id}` (Story 5.4), the same row as in the list. */
export function useClip(clipId: string) {
  return useQuery({
    queryKey: queryKeys.clip(clipId),
    queryFn: ({ signal }) => apiGet("/api/clips/{clip_id}", { params: { clip_id: clipId }, signal }),
    refetchInterval: (query) => clipPollInterval(query.state.data),
  });
}
