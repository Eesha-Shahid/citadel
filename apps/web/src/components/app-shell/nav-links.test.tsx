import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { NavLinks } from "./nav-links";

let pathname = "/w/org-1/search";
vi.mock("next/navigation", () => ({ usePathname: () => pathname }));

describe("NavLinks", () => {
  it("marks only the open page as current", () => {
    pathname = "/w/org-1/search";
    render(<NavLinks orgId="org-1" variant="rail" />);

    expect(screen.getByRole("link", { name: "Search" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "Documents" })).not.toHaveAttribute("aria-current");
  });

  it("keeps a section current on its inner pages", () => {
    pathname = "/w/org-1/documents/doc-9";
    render(<NavLinks orgId="org-1" variant="rail" />);

    expect(screen.getByRole("link", { name: "Documents" })).toHaveAttribute("aria-current", "page");
  });
});