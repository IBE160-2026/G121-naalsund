import type { Metadata } from "next";

import { SignupPage } from "@/modules/identity";

export const metadata: Metadata = { title: "Create account · AIcoach" };

export default function Page() {
  return <SignupPage />;
}
