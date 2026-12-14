"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useActionState, useState } from "react";

import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/text-field";
import { ApiError, login } from "@/lib/auth";

type Field = "email" | "password";
type Errors = Partial<Record<Field, string>>;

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

export function LoginForm() {
  const router = useRouter();
  const [values, setValues] = useState({ email: "", password: "" });
  const [errors, setErrors] = useState<Errors>({});

  // React runs this when the form is submitted.
  // Whatever it returns becomes `formError`. `pending` is true while it runs.
  const [formError, signIn, pending] = useActionState(async (): Promise<string | null> => {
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
      await login(values.email.trim(), values.password);
    } catch (error) {
      return error instanceof ApiError ? error.message : "Something went wrong. Please try again.";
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
      <h1 className="text-[24px] leading-tight font-semibold tracking-[-0.02em]">Welcome back</h1>
      <p className="mt-1.5 text-[13.5px] text-muted">Sign in to your Citadel workspace.</p>

      {formError && (
        <div role="alert" className="mt-6 rounded-lg border border-[#EFDCDD] bg-coral-soft px-3 py-2.5 text-[13px] text-[#9C4246]">
          {formError}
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
        <TextField
          id="password"
          label="Password"
          type="password"
          autoComplete="current-password"
          value={values.password}
          error={errors.password}
          onChange={(e) => handleChange("password", e.target.value)}
          onBlur={() => handleBlur("password")}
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