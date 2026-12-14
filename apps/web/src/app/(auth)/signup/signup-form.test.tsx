import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, signup } from "@/lib/auth";

import { SignupForm } from "./signup-form";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("@/lib/auth", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/auth")>()),
  signup: vi.fn(),
}));

beforeEach(() => vi.clearAllMocks());

function fill(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

function fillAll() {
  fill("Full name", " Eesha Shahid ");
  fill("Work email", " eesha@acme.com ");
  fill("Password", "Citadel-is-great");
}

describe("SignupForm", () => {
  it("creates the account and goes to the app", async () => {
    vi.mocked(signup).mockResolvedValue({ id: "u1", email: "eesha@acme.com", name: "Eesha Shahid" });
    render(<SignupForm />);
    fillAll();
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    await vi.waitFor(() => expect(push).toHaveBeenCalledWith("/"));
    expect(signup).toHaveBeenCalledWith({
      name: "Eesha Shahid",
      email: "eesha@acme.com",
      password: "Citadel-is-great",
    });
  });

  it("shows how strong the password is while you type", async () => {
    render(<SignupForm />);
    fill("Password", "Password1!");
    expect(await screen.findByText("Weak.")).toBeInTheDocument();
    expect(screen.getByText("This is similar to a commonly used password.")).toBeInTheDocument();

    fill("Password", "tram-velvet-orbit-42");
    expect(await screen.findByText("Strong.")).toBeInTheDocument();
  });

  it("warns when the password contains your name", async () => {
    render(<SignupForm />);
    fill("Full name", "Eesha Shahid");
    fill("Password", "eesha2026");

    expect(await screen.findByText("Don't use your name or email in your password.")).toBeInTheDocument();
  });

  it("offers to sign in when the email already has an account", async () => {
    vi.mocked(signup).mockRejectedValue(new ApiError(409, "An account with this email already exists."));
    render(<SignupForm />);
    fillAll();
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("This email already has an account");
    expect(screen.getByRole("link", { name: "Sign in instead" })).toHaveAttribute("href", "/login");
    expect(push).not.toHaveBeenCalled();
  });

  it("won't send a password that's too short", async () => {
    render(<SignupForm />);
    fill("Full name", "Eesha");
    fill("Work email", "eesha@acme.com");
    fill("Password", "short");
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Use at least 8 characters.");
    expect(signup).not.toHaveBeenCalled();
  });
});