"use client";

import { MD_QUERY, useMedia } from "@/shared/evidence";

/**
 * Below 768px the result reads in its phone order (Story 4.11). The server snapshot (and a browser
 * without matchMedia) is the desktop layout, since `useMedia` answers `true` there.
 */
export function usePhoneLayout(): boolean {
  return !useMedia(MD_QUERY);
}
