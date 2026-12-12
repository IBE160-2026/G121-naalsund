import type { Metadata } from "next";

import { SigninPage } from "@/modules/identity";

export const metadata: Metadata = { title: "Sign in · AIcoach" };

export default function Page() {
  return <SigninPage />;
}
