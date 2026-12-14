import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { logout } from "@/lib/auth";

import { SignOutButton } from "./sign-out-button";

const push = vi.fn();
const refresh = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, refresh }) }));
vi.mock("@/lib/auth", () => ({ logout: vi.fn() }));

beforeEach(() => vi.clearAllMocks());

describe("SignOutButton", () => {
  it("signs out and goes to the sign-in page", async () => {
    vi.mocked(logout).mockResolvedValue(undefined);
    render(<SignOutButton />);
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));

    await vi.waitFor(() => expect(push).toHaveBeenCalledWith("/login"));
    expect(refresh).toHaveBeenCalled();
  });

  it("says so if signing out fails, and stays put", async () => {
    vi.mocked(logout).mockRejectedValue(new Error("offline"));
    render(<SignOutButton />);
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Couldn't sign out");
    expect(push).not.toHaveBeenCalled();
  });
});