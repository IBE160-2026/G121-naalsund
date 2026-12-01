"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter, useSearchParams } from "next/navigation";
import { useRef, useState, type FormEvent } from "react";

import { ApiError, apiSend, queryKeys, type SigninIn } from "@/shared/api";
import { Button, InlineMessage, Input } from "@/shared/ui";

import { SIGNIN_COPY as COPY } from "./copy";
import { safeNext } from "./next";
import { useRedirectIfSignedIn } from "./useRedirectIfSignedIn";
import { validateEmail } from "./validation";

type Errors = { email?: string; form?: string };

/** The sign-in form (UX-DR36, UX-DR46): errors only on submit; the mismatch line under the form. */
export function SigninForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const queryClient = useQueryClient();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const emailRef = useRef<HTMLInputElement>(null);

  const signin = useMutation({
    mutationFn: (body: SigninIn) => apiSend("post", "/api/auth/signin", { body }),
    onSuccess: (me) => {
      queryClient.setQueryData(queryKeys.me, me);
      router.push(safeNext(searchParams.get("next")));
    },
    onError: (error) => {
      if (!(error instanceof ApiError)) {
        setErrors({ form: COPY.network });
        return;
      }
      if (error.code === "invalid_credentials" || error.code === "password_invalid") {
        setErrors({ form: COPY.mismatch });
        return;
      }
      setErrors({ form: COPY.failed });
    },
  });

  const busy = signin.isPending || signin.isSuccess;
  // A signed-in visitor goes to /swing/new, but never while this form's own sign-in runs.
  useRedirectIfSignedIn(signin.isIdle || signin.isError);

  function onChange(field: "email" | "password", value: string) {
    if (field === "email") setEmail(value);
    else setPassword(value);
    // Any change clears the form line; only an email change clears the email line.
    setErrors((current) => {
      if (!current.form && !(field === "email" && current.email)) return current;
      return field === "email" ? {} : { email: current.email };
    });
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    if (!validateEmail(email)) {
      setErrors({ email: COPY.emailInvalid });
      emailRef.current?.focus();
      return;
    }
    setErrors({});
    signin.mutate({ email, password });
  }

  return (
    <form noValidate onSubmit={onSubmit} className="flex flex-col gap-5" aria-busy={busy || undefined}>
      <Input
        ref={emailRef}
        id="signin-email"
        name="email"
        type="email"
        label={COPY.email}
        autoComplete="email"
        inputMode="email"
        autoCapitalize="none"
        spellCheck={false}
        value={email}
        onChange={(e) => onChange("email", e.target.value)}
        error={errors.email}
      />
      <Input
        id="signin-password"
        name="password"
        type="password"
        label={COPY.password}
        autoComplete="current-password"
        value={password}
        onChange={(e) => onChange("password", e.target.value)}
      />
      <div className="flex flex-col items-stretch gap-3">
        <Button type="submit" disabled={busy} className="w-full">
          {COPY.submit}
        </Button>
        {errors.form ? <InlineMessage>{errors.form}</InlineMessage> : null}
      </div>
    </form>
  );
}
