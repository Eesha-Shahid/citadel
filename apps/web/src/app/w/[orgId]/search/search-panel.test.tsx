import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SearchResponse, SearchResult } from "@/lib/search";

import { SearchPanel } from "./search-panel";

const searchDocuments = vi.fn();
vi.mock("@/lib/search", async (original) => ({
  ...(await original<typeof import("@/lib/search")>()),
  searchDocuments: (...args: unknown[]) => searchDocuments(...args),
}));

function result(overrides: Partial<SearchResult> = {}): SearchResult {
  return {
    chunk_id: "c1",
    document_id: "d1",
    document_title: "Refund policy",
    page: 2,
    text: "Refunds take fourteen days.",
    score: 0.03,
    matched_by: ["meaning", "words"],
    headline: [
      { text: "Refunds", match: true },
      { text: " take fourteen days.", match: false },
    ],
    ...overrides,
  };
}

function answer(overrides: Partial<SearchResponse> = {}) {
  return { ok: true, data: { query: "refunds", degraded: false, results: [result()], ...overrides } };
}

function ask(question: string) {
  fireEvent.change(screen.getByLabelText("Your question"), { target: { value: question } });
  fireEvent.click(screen.getByRole("button", { name: "Search" }));
}

describe("SearchPanel", () => {
  beforeEach(() => searchDocuments.mockReset());

  it("shows each passage with its document, page and how it matched", async () => {
    searchDocuments.mockResolvedValue(answer());
    render(<SearchPanel orgId="org-1" documentCount={3} />);

    ask("  How long do refunds take?  ");

    // The question's word is highlighted in the snippet.
    expect((await screen.findByText("Refunds")).tagName).toBe("MARK");
    expect(screen.getByText("Refund policy")).toBeInTheDocument();
    expect(screen.getByText("Page 2")).toBeInTheDocument();
    expect(screen.getByText("Matched by meaning and words")).toBeInTheDocument();
    expect(searchDocuments).toHaveBeenCalledWith("org-1", "How long do refunds take?");
  });

  it("doesn't search for an empty question", () => {
    render(<SearchPanel orgId="org-1" documentCount={3} />);
    ask("   ");
    expect(searchDocuments).not.toHaveBeenCalled();
  });

  it("says when results only match words", async () => {
    searchDocuments.mockResolvedValue(answer({ degraded: true }));
    render(<SearchPanel orgId="org-1" documentCount={3} />);

    ask("refunds");

    expect(await screen.findByText(/only match your words/)).toBeInTheDocument();
  });

  it("says when nothing matches", async () => {
    searchDocuments.mockResolvedValue(answer({ results: [] }));
    render(<SearchPanel orgId="org-1" documentCount={3} />);

    ask("zebra");

    expect(await screen.findByText("No passages match")).toBeInTheDocument();
  });

  it("explains a failure and lets you search again", async () => {
    searchDocuments.mockResolvedValue({ ok: false, message: "Couldn't reach Citadel." });
    render(<SearchPanel orgId="org-1" documentCount={3} />);

    ask("refunds");

    expect(await screen.findByRole("alert")).toHaveTextContent("Couldn't reach Citadel.");
    expect(screen.getByRole("button", { name: "Search" })).toBeEnabled();
  });

  it("can open a cut passage in full", async () => {
    const cut = result({
      text: "Our policy. Refunds take fourteen days. Ask the store.",
      headline: [
        { text: "… ", match: false },
        { text: "Refunds", match: true },
        { text: " take fourteen days. …", match: false },
      ],
    });
    searchDocuments.mockResolvedValue(answer({ results: [cut] }));
    render(<SearchPanel orgId="org-1" documentCount={3} />);

    ask("refunds");
    fireEvent.click(
      await screen.findByRole("button", { name: "Show the whole passage" }),
    );

    expect(
      await screen.findByText(
        "Our policy. Refunds take fourteen days. Ask the store.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Show less" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
  });

  it("has nothing more to show when the snippet is the whole passage", async () => {
    searchDocuments.mockResolvedValue(answer());
    render(<SearchPanel orgId="org-1" documentCount={3} />);

    ask("refunds");
    await screen.findByText("Refunds");

    expect(
      screen.queryByRole("button", { name: "Show the whole passage" }),
    ).not.toBeInTheDocument();
  });
});