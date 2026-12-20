import { act, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useRefreshWhile } from "./use-refresh-while";

const refresh = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

function Probe({ active }: { active: boolean }) {
  useRefreshWhile(active, 3000);
  return null;
}

function setVisibility(state: "visible" | "hidden") {
  Object.defineProperty(document, "visibilityState", { value: state, configurable: true });
}

describe("useRefreshWhile", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    refresh.mockReset();
    setVisibility("visible");
  });
  afterEach(() => vi.useRealTimers());

  it("refreshes every few seconds while active", () => {
    render(<Probe active />);

    act(() => vi.advanceTimersByTime(9000));

    expect(refresh).toHaveBeenCalledTimes(3);
  });

  it("does nothing when there's nothing to wait for", () => {
    render(<Probe active={false} />);

    act(() => vi.advanceTimersByTime(9000));

    expect(refresh).not.toHaveBeenCalled();
  });

  it("stops once it's no longer active", () => {
    const { rerender } = render(<Probe active />);
    act(() => vi.advanceTimersByTime(3000));

    rerender(<Probe active={false} />);
    act(() => vi.advanceTimersByTime(9000));

    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("pauses while the tab is hidden, and catches up when you come back", () => {
    render(<Probe active />);
    setVisibility("hidden");
    act(() => vi.advanceTimersByTime(9000));
    expect(refresh).not.toHaveBeenCalled();

    setVisibility("visible");
    act(() => {
      document.dispatchEvent(new Event("visibilitychange"));
    });

    expect(refresh).toHaveBeenCalledTimes(1);
  });
});