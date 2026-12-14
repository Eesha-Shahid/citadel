"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useActionState, useState } from "react";

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { FormAlert } from "@/components/ui/form-alert";
import { PasswordField } from "@/components/ui/password-field";
import { TextField } from "@/components/ui/text-field";
import { ApiError, login } from "@/lib/auth";
import { safeNext } from "@/lib/redirect";

type Field = "email" | "password";
type Errors = Partial<Record<Field, string>>;

/** A problem with the whole form, shown in the box above it. */
type Problem = { title: string; hint: string; kind?: "error" | "offline" };

const EMAIL_SHAPE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** Returns a message if the value is wrong, or undefined if it's fine. */
function validate(field: Field, value: string): string | undefined {
  if (field === "email") {
    if (!value.trim()) return "Enter your email.";
    if (!EMAIL_SHAPE.test(value.trim())) return "Enter an email like name@company.com.";
  }
  if (field === "password" && !value) return "Enter your password.";
  return undefined;
}

/** Turns an error into words a person can act on. */
function explain(error: unknown): Problem {
  if (error instanceof ApiError && error.status === 401) {
    return {
      title: "That email and password don't match",
      hint: "Check for typos, or try the email you signed up with.",
    };
  }
  if (error instanceof ApiError && error.status === 0) {
    return { title: "Can't reach Citadel", hint: "Check your connection, then try again.", kind: "offline" };
  }
  return { title: "Something went wrong on our side", hint: "Please try again in a moment." };
}

export function LoginForm() {
  const router = useRouter();
  const [values, setValues] = useState({ email: "", password: "" });
  const [remember, setRemember] = useState(true);
  const [errors, setErrors] = useState<Errors>({});

  // React runs this when the form is submitted.
  // Whatever it returns becomes `problem`. `pending` is true while it runs.
  const [problem, signIn, pending] = useActionState(async (): Promise<Problem | null> => {
    const found: Errors = {
      email: validate("email", values.email),
      password: validate("password", values.password),
    };
    setErrors(found);
    if (found.email || found.password) {
      document.getElementById(found.email ? "email" : "password")?.focus();
      return null;
    }

    try {
      await login(values.email.trim(), values.password, remember);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        // The email is probably right. Clear the password so they can retype it.
        setValues((current) => ({ ...current, password: "" }));
        document.getElementById("password")?.focus();
      }
      return explain(error);
    }
    // Back to where they were heading, if the guard sent them here.
    router.push(safeNext(new URLSearchParams(window.location.search).get("next")));
    return null;
  }, null);

  function handleChange(field: Field, value: string) {
    setValues((current) => ({ ...current, [field]: value }));
    // As soon as they start fixing a field, hide its error.
    if (errors[field]) setErrors((current) => ({ ...current, [field]: undefined }));
  }

  function handleBlur(field: Field) {
    setErrors((current) => ({ ...current, [field]: validate(field, values[field]) }));
  }

  return (
    <div>
      <h1 className="text-[28px] leading-[1.2] font-semibold tracking-[-0.02em]">Welcome back</h1>
      <p className="mt-2 text-[14px] text-muted">Sign in to your Citadel workspace.</p>

      {problem && (
        <div className="mt-6">
          <FormAlert {...problem} />
        </div>
      )}

      <form noValidate action={signIn} className="mt-6 space-y-4">
        <TextField
          id="email"
          label="Email"
          type="email"
          autoComplete="email"
          placeholder="name@company.com"
          value={values.email}
          error={errors.email}
          onChange={(e) => handleChange("email", e.target.value)}
          onBlur={() => handleBlur("email")}
        />
        <PasswordField
          id="password"
          label="Password"
          autoComplete="current-password"
          value={values.password}
          error={errors.password}
          onChange={(e) => handleChange("password", e.target.value)}
          onBlur={() => handleBlur("password")}
        />
        <Checkbox
          label="Keep me signed in for 30 days"
          checked={remember}
          onChange={(e) => setRemember(e.target.checked)}
        />
        <Button type="submit" loading={pending} className="w-full">
          {pending ? "Signing in" : "Sign in"}
        </Button>
      </form>

      <p className="mt-6 text-[13px] text-muted">
        New to Citadel?{" "}
        <Link href="/signup" className="font-[480] text-violet hover:text-violet-deep">
          Create an account
        </Link>
      </p>
    </div>
  );
}