// `/account`: the player's email and sign out (Story 1.6), behind sign-in inside the app shell.
import type { Metadata } from "next";

import { AccountPage } from "@/modules/account";

export const metadata: Metadata = { title: "Account · AIcoach" };

// Every page under `(app)` sets this (see `(app)/layout.tsx`).
export const instant = false;

export default function AccountRoute() {
  return <AccountPage />;
}
