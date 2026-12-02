"use client";

import { useRedirectIfSignedIn } from "./useRedirectIfSignedIn";

/**
 * A render-nothing island for public pages (the landing `/`): a signed-in visitor goes to
 * `/swing/new` (UX-DR45). A 401 or any other failure leaves the page as it is, with no message.
 */
export function RedirectIfSignedIn() {
  useRedirectIfSignedIn();
  return null;
}
