import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, login } from "@/lib/auth";

import { LoginForm } from "./login-form";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("@/lib/auth", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/auth")>()),
  login: vi.fn(),
}));

beforeEach(() => vi.clearAllMocks());

function fill(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

describe("LoginForm", () => {
  it("doesn't complain while you type, only when you leave the field", () => {
    render(<LoginForm />);
    fill("Email", "eesha@");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();

    fireEvent.blur(screen.getByLabelText("Email"));
    expect(screen.getByRole("alert")).toHaveTextContent("Enter an email like name@company.com.");
  });

  it("signs in and goes to the app", async () => {
    vi.mocked(login).mockResolvedValue({ id: "u1", email: "eesha@acme.com", name: "Eesha" });
    render(<LoginForm />);
    fill("Email", " eesha@acme.com ");
    fill("Password", "correct-horse-1");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    await vi.waitFor(() => expect(push).toHaveBeenCalledWith("/"));
    expect(login).toHaveBeenCalledWith("eesha@acme.com", "correct-horse-1");
  });

  it("shows the API's message and keeps what you typed", async () => {
    vi.mocked(login).mockRejectedValue(new ApiError(401, "Incorrect email or password."));
    render(<LoginForm />);
    fill("Email", "eesha@acme.com");
    fill("Password", "wrong");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password.");
    expect(screen.getByLabelText("Email")).toHaveValue("eesha@acme.com");
    expect(push).not.toHaveBeenCalled();
  });

  it("doesn't call the API when fields are empty", async () => {
    render(<LoginForm />);
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Enter your email.")).toBeInTheDocument();
    expect(screen.getByText("Enter your password.")).toBeInTheDocument();
    expect(login).not.toHaveBeenCalled();
  });
});