"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useActionState, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { FormAlert } from "@/components/ui/form-alert";
import { PasswordField } from "@/components/ui/password-field";
import { StrengthMeter } from "@/components/ui/strength-meter";
import { TextField } from "@/components/ui/text-field";
import { ApiError, signup } from "@/lib/auth";
import { loadPasswordChecker, MIN_PASSWORD_LENGTH, NO_STRENGTH, passwordStrength } from "@/lib/password";

type Field = "name" | "email" | "password";
type Errors = Partial<Record<Field, string>>;
type Problem = { title: string; hint: string; kind?: "error" | "offline"; emailTaken?: boolean };

const EMAIL_SHAPE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** Returns a message if the value is wrong, or undefined if it's fine. */
function validate(field: Field, value: string): string | undefined {
  if (field === "name" && !value.trim()) return "Enter your name.";
  if (field === "email") {
    if (!value.trim()) return "Enter your work email.";
    if (!EMAIL_SHAPE.test(value.trim())) return "Enter an email like name@company.com.";
  }
  if (field === "password" && value.length < MIN_PASSWORD_LENGTH) {
    return `Use at least ${MIN_PASSWORD_LENGTH} characters.`;
  }
  return undefined;
}

/** Turns an error into words a person can act on. */
function explain(error: unknown): Problem {
  if (error instanceof ApiError && error.status === 409) {
    return {
      title: "This email already has an account",
      hint: "Sign in instead, or use a different email.",
      emailTaken: true,
    };
  }
  if (error instanceof ApiError && error.status === 0) {
    return { title: "Can't reach Citadel", hint: "Check your connection, then try again.", kind: "offline" };
  }
  return { title: "Something went wrong on our side", hint: "Please try again in a moment." };
}

export function SignupForm() {
  const router = useRouter();
  const [values, setValues] = useState({ name: "", email: "", password: "" });
  const [errors, setErrors] = useState<Errors>({});
  const [strength, setStrength] = useState(NO_STRENGTH);

  // Re-rate the password whenever it, the name or the email changes.
  useEffect(() => {
    let stillCurrent = true;
    passwordStrength(values.password, [values.name, values.email])
      .then((result) => {
        // Ignore an old answer that arrives after a newer keystroke.
        if (stillCurrent) setStrength(result);
      })
      .catch(() => {
        // The checker couldn't download. The meter just stays hidden.
      });
    return () => {
      stillCurrent = false;
    };
  }, [values.password, values.name, values.email]);

  const [problem, createAccount, pending] = useActionState(async (): Promise<Problem | null> => {
    const found: Errors = {
      name: validate("name", values.name),
      email: validate("email", values.email),
      password: validate("password", values.password),
    };
    setErrors(found);
    const firstBad = (["name", "email", "password"] as const).find((field) => found[field]);
    if (firstBad) {
      document.getElementById(firstBad)?.focus();
      return null;
    }

    try {
      await signup({ name: values.name.trim(), email: values.email.trim(), password: values.password });
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) document.getElementById("email")?.focus();
      return explain(error);
    }
    router.push("/");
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
      <h1 className="text-[28px] leading-[1.2] font-semibold tracking-[-0.02em]">Create your account</h1>
      <p className="mt-2 text-[14px] text-muted">Get your own workspace in under a minute.</p>

      {problem && (
        <div className="mt-6">
          <FormAlert
            title={problem.title}
            hint={problem.hint}
            kind={problem.kind}
            action={
              problem.emailTaken && (
                <Link href="/login" className="font-[480] text-violet hover:text-violet-deep">
                  Sign in instead
                </Link>
              )
            }
          />
        </div>
      )}

      <form noValidate action={createAccount} className="mt-6 space-y-4">
        <TextField
          id="name"
          label="Full name"
          autoComplete="name"
          value={values.name}
          error={errors.name}
          valid={values.name.trim().length > 0}
          onChange={(e) => handleChange("name", e.target.value)}
          onBlur={() => handleBlur("name")}
        />
        <TextField
          id="email"
          label="Work email"
          type="email"
          autoComplete="email"
          placeholder="name@company.com"
          value={values.email}
          error={errors.email}
          onChange={(e) => handleChange("email", e.target.value)}
          onBlur={() => handleBlur("email")}
        />
        <div>
          <PasswordField
            id="password"
            label="Password"
            autoComplete="new-password"
            aria-describedby="password-strength"
            value={values.password}
            error={errors.password}
            onFocus={() => void loadPasswordChecker().catch(() => {})}
            onChange={(e) => handleChange("password", e.target.value)}
            onBlur={() => handleBlur("password")}
          />
          {!errors.password && <StrengthMeter id="password-strength" {...strength} />}
        </div>
        <Button type="submit" loading={pending} className="w-full">
          {pending ? "Creating your account" : "Create account"}
        </Button>
      </form>

      <p className="mt-4 text-[12px] text-faint">
        By continuing you agree to the{" "}
        <a href="#terms" className="underline underline-offset-2 hover:text-ink">
          Terms
        </a>{" "}
        and{" "}
        <a href="#privacy" className="underline underline-offset-2 hover:text-ink">
          Privacy policy
        </a>
        .
      </p>
      <p className="mt-5 text-[13px] text-muted">
        Already have an account?{" "}
        <Link href="/login" className="font-[480] text-violet hover:text-violet-deep">
          Sign in
        </Link>
      </p>
    </div>
  );
}