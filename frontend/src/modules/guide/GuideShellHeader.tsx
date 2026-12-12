"use client";

import { useRegisterShellHeader } from "@/shared/layout";

import { GUIDE_COPY } from "./copy";

/**
 * Tells the app shell's phone top bar the guide's title (and, on a step page, the back target).
 * Renders nothing; outside the shell (signed out) it does nothing.
 */
export function GuideShellHeader({ backHref }: { backHref?: string }) {
  useRegisterShellHeader({ title: GUIDE_COPY.shellTitle, backHref });
  return null;
}
