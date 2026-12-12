import Link from "next/link";
import { Suspense } from "react";

import { Wordmark } from "@/shared/layout";
import { Placeholder } from "@/shared/ui";

import { SIGNIN_COPY as COPY } from "./copy";
import { SigninForm } from "./SigninForm";

/** Stand-in in the form's final layout while the query string is read (never a spinner). */
function SigninFormPlaceholder() {
  return (
    <div aria-busy="true" className="flex flex-col gap-5">
      <Placeholder className="h-[78px] w-full" />
      <Placeholder className="h-[78px] w-full" />
      <Placeholder className="h-14 w-full rounded-full md:h-13" />
    </div>
  );
}

/** `/signin` (public): sign in and go back to the page asked for (Story 1.5, UX-DR36). */
export function SigninPage() {
  return (
    <main className="flex flex-1 justify-center bg-paper px-gutter-mobile py-7">
      <div className="flex w-full max-w-[400px] min-w-0 flex-col gap-6">
        <Wordmark size="signin" />
        <header className="flex flex-col gap-2">
          <h1 className="type-screen-headline-mobile text-ink">{COPY.title}</h1>
          <p className="type-body text-ink-2">{COPY.subtitle}</p>
        </header>
        {/* useSearchParams (for `next`) needs a Suspense boundary for the static build. */}
        <Suspense fallback={<SigninFormPlaceholder />}>
          <SigninForm />
        </Suspense>
        <p className="type-body text-ink">
          <Link href="/signup" className="inline-flex min-h-11 items-center text-ink underline underline-offset-2">
            {COPY.createAccount}
          </Link>
        </p>
      </div>
    </main>
  );
}
