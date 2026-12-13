import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiStatus } from "./api-status";

afterEach(() => vi.unstubAllGlobals());

describe("ApiStatus", () => {
  it("shows online when the API health check succeeds", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true }));
    render(<ApiStatus />);
    expect(await screen.findByText("API online")).toBeInTheDocument();
  });

  it("shows offline when the API cannot be reached", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("network down")));
    render(<ApiStatus />);
    expect(await screen.findByText("API offline")).toBeInTheDocument();
  });
});
