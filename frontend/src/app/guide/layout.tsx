// The public filming guide's frame (Story 3.1, UX-DR5, UX-DR37): signed out, the landing header
// with Sign in / Create account (the landing's in-page anchors do not exist here); signed in, the
// app shell with empty slots. Not under `(app)`: the guide is public, nothing waits for sign-in.
import type { ReactNode } from "react";

import { PublicOrShellFrame } from "@/shared/layout";
import type { LandingHeaderLink } from "@/shared/layout";

const GUIDE_HEADER_LINKS: readonly LandingHeaderLink[] = [
  { href: "/signin", label: "Sign in" },
  { href: "/signup", label: "Create account", variant: "primary" },
];

export default function GuideLayout({ children }: { children: ReactNode }) {
  return <PublicOrShellFrame links={GUIDE_HEADER_LINKS}>{children}</PublicOrShellFrame>;
}
