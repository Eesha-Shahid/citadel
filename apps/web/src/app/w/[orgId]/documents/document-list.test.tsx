import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Document } from "@/lib/documents";

import { DocumentList } from "./document-list";

const refresh = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ refresh }),
}));

const retryDocument = vi.fn();
vi.mock("@/lib/documents", async (original) => ({
  ...(await original<typeof import("@/lib/documents")>()),
  retryDocument: (...args: unknown[]) => retryDocument(...args),
}));

function doc(overrides: Partial<Document> = {}): Document {
  return {
    id: "doc-1",
    title: "Refund policy",
    filename: "Refund policy.pdf",
    content_type: "application/pdf",
    size_bytes: 1000,
    status: "failed",
    error: "Something went wrong while reading this file. Try again in a minute.",
    warning: null,
    page_count: null,
    created_at: "2026-12-17T08:00:00Z",
    processed_at: null,
    ...overrides,
  };
}

describe("Try again", () => {
  beforeEach(() => {
    refresh.mockReset();
    retryDocument.mockReset();
  });

  it("shows on documents that need attention", () => {
    render(<DocumentList orgId="org-1" documents={[doc()]} canRetry />);
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("does not show on documents that are fine", () => {
    render(<DocumentList orgId="org-1" documents={[doc({ status: "ready", error: null })]} canRetry />);
    expect(screen.queryByRole("button", { name: "Try again" })).not.toBeInTheDocument();
  });

  it("does not show for viewers", () => {
    render(<DocumentList orgId="org-1" documents={[doc()]} canRetry={false} />);
    expect(screen.queryByRole("button", { name: "Try again" })).not.toBeInTheDocument();
  });

  it("asks the API, then reloads the list", async () => {
    retryDocument.mockResolvedValue(null);
    render(<DocumentList orgId="org-1" documents={[doc()]} canRetry />);

    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    await waitFor(() => expect(refresh).toHaveBeenCalled());
    expect(retryDocument).toHaveBeenCalledWith("org-1", "doc-1");
    // Still busy until the fresh list arrives, so it can't be queued twice.
    expect(screen.getByRole("button", { name: "Trying again" })).toBeDisabled();
  });

  it("explains when it could not try again", async () => {
    retryDocument.mockResolvedValue("Couldn't reach Citadel. Check your connection.");
    render(<DocumentList orgId="org-1" documents={[doc()]} canRetry />);

    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Couldn't reach Citadel");
    expect(screen.getByRole("button", { name: "Try again" })).toBeEnabled();
    expect(refresh).not.toHaveBeenCalled();
  });
});

describe("Warnings", () => {
  it("shows on documents that are ready but may be hard to search", () => {
    const warning = "Words run together on page 2, so search may miss some of them.";
    render(
      <DocumentList
        orgId="org-1"
        documents={[doc({ status: "ready", error: null, page_count: 3, warning })]}
        canRetry
      />,
    );

    expect(screen.getByText(warning)).toBeInTheDocument();
    // A warning isn't a failure: the document is still Ready and searchable.
    expect(screen.queryByText("Needs attention")).not.toBeInTheDocument();
  });
});