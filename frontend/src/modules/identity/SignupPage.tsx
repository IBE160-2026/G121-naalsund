import Link from "next/link";

import { Wordmark } from "@/shared/layout";

import { COPY } from "./copy";
import { SignupForm } from "./SignupForm";

/** `/signup` (public): create an account with the one library consent (Story 1.4). */
export function SignupPage() {
  return (
    <main className="flex flex-1 justify-center bg-paper px-gutter-mobile py-7">
      <div className="flex w-full max-w-[400px] min-w-0 flex-col gap-6">
        <Wordmark size="rail" />
        <header className="flex flex-col gap-2">
          <h1 className="type-screen-headline-mobile text-ink">{COPY.title}</h1>
          <p className="type-body text-ink-2">{COPY.subtitle}</p>
        </header>
        <SignupForm />
        <div className="flex flex-col gap-1 type-body text-ink-2">
          <p>{COPY.stored}</p>
          <p>{COPY.deletable}</p>
        </div>
        <div className="flex flex-col gap-2">
          <p className="type-meta text-ink-2">{COPY.rightHanded}</p>
          <p className="type-body text-ink">
            {COPY.haveAccount}{" "}
            <Link href="/signin" className="text-ink underline underline-offset-2">
              {COPY.signIn}
            </Link>
          </p>
        </div>
      </div>
    </main>
  );
}
