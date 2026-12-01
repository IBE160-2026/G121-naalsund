"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState, type FormEvent, type ReactNode } from "react";

import { ApiError, apiSend, queryKeys, useConfig, type SignupIn } from "@/shared/api";
import { Button, Checkbox, InlineMessage, Input, Placeholder } from "@/shared/ui";

import { COPY } from "./copy";
import { AFTER_AUTH } from "./next";
import { useRedirectIfSignedIn } from "./useRedirectIfSignedIn";
import { validateEmail, validatePassword } from "./validation";

type Errors = {
  email?: ReactNode;
  password?: ReactNode;
  consent?: string;
  form?: string;
};

const HINT_ID = "signup-consent-hint";

const linkClass = "text-ink underline underline-offset-2";

/** The sign-up form (UX-DR36, UX-DR46): errors only on submit, under the field concerned. */
export function SignupForm() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const config = useConfig();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [ticked, setTicked] = useState(false);
  const [errors, setErrors] = useState<Errors>({});
  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);
  const consentRef = useRef<HTMLInputElement>(null);

  const signup = useMutation({
    mutationFn: (body: SignupIn) => apiSend("post", "/api/auth/signup", { body }),
    onSuccess: (me) => {
      queryClient.setQueryData(queryKeys.me, me);
      router.push(AFTER_AUTH);
    },
    onError: async (error) => {
      if (!(error instanceof ApiError)) {
        setErrors({ form: COPY.network });
        return;
      }
      switch (error.code) {
        case "email_invalid":
          setErrors({ email: COPY.emailInvalid });
          emailRef.current?.focus();
          return;
        case "password_invalid":
          setErrors({ password: COPY.passwordInvalid });
          passwordRef.current?.focus();
          return;
        case "email_taken":
          setErrors({
            email: (
              <>
                {COPY.emailTaken}{" "}
                <Link href="/signin" className={linkClass}>
                  {COPY.signInInstead}
                </Link>
              </>
            ),
          });
          emailRef.current?.focus();
          return;
        case "consent_required":
          setErrors({ consent: COPY.consentRequired });
          return;
        case "consent_outdated":
          setTicked(false);
          setErrors({ consent: COPY.consentOutdated });
          await queryClient.refetchQueries({ queryKey: queryKeys.config });
          consentRef.current?.focus();
          return;
        default:
          setErrors({ form: COPY.failed });
      }
    },
  });

  /** An error clears when its input changes. */
  function clearError(field: keyof Errors) {
    setErrors((current) => {
      if (!(field in current)) return current;
      const next = { ...current };
      delete next[field];
      return next;
    });
  }

  // A signed-in visitor goes to /swing/new, but never while this form's own sign-up runs.
  useRedirectIfSignedIn(signup.isIdle || signup.isError);

  const consent = config.data?.consent;
  const busy = signup.isPending || signup.isSuccess;
  const disabled = !ticked || !consent || busy;

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (disabled) return;
    const next: Errors = {};
    if (!validateEmail(email)) next.email = COPY.emailInvalid;
    if (!validatePassword(password)) next.password = COPY.passwordInvalid;
    setErrors(next);
    if (next.email) emailRef.current?.focus();
    else if (next.password) passwordRef.current?.focus();
    if (next.email || next.password) return;
    signup.mutate({ email, password, consent: true, consent_version: consent.version });
  }

  let consentField: ReactNode;
  if (consent) {
    consentField = (
      <Checkbox
        key="consent"
        ref={consentRef}
        id="signup-consent"
        name="consent"
        checked={ticked}
        onChange={(e) => {
          setTicked(e.target.checked);
          clearError("consent");
        }}
        label={consent.text}
        error={errors.consent}
      />
    );
  } else if (config.isError) {
    consentField = (
      <InlineMessage className="py-[11px]">
        {COPY.loadFailed}{" "}
        <button type="button" className={`cursor-pointer ${linkClass}`} onClick={() => config.refetch()}>
          {COPY.tryAgain}
        </button>
      </InlineMessage>
    );
  } else {
    consentField = (
      // Its own key: the loading box is uncontrolled and must not turn into the controlled one.
      <Checkbox
        key="consent-loading"
        id="signup-consent-loading"
        disabled
        aria-label={COPY.consentLoading}
        label={<Placeholder className="h-[63px] w-full" />}
      />
    );
  }

  return (
    <form noValidate onSubmit={onSubmit} className="flex flex-col gap-5" aria-busy={busy || undefined}>
      <Input
        ref={emailRef}
        id="signup-email"
        name="email"
        type="email"
        label={COPY.email}
        autoComplete="email"
        inputMode="email"
        autoCapitalize="none"
        spellCheck={false}
        value={email}
        onChange={(e) => {
          setEmail(e.target.value);
          clearError("email");
        }}
        error={errors.email}
      />
      <Input
        ref={passwordRef}
        id="signup-password"
        name="password"
        type="password"
        label={COPY.password}
        autoComplete="new-password"
        value={password}
        onChange={(e) => {
          setPassword(e.target.value);
          clearError("password");
        }}
        error={errors.password}
      />
      {consentField}
      <div className="flex flex-col items-stretch gap-3">
        <Button type="submit" disabled={disabled} aria-describedby={ticked ? undefined : HINT_ID} className="w-full">
          {COPY.submit}
        </Button>
        {!ticked ? (
          <p id={HINT_ID} className="text-center type-meta text-ink-2">
            {COPY.consentHint}
          </p>
        ) : null}
        {errors.form ? <InlineMessage>{errors.form}</InlineMessage> : null}
      </div>
    </form>
  );
}
