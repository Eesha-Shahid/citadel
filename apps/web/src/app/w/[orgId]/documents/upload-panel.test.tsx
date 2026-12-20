import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { UploadPanel } from "./upload-panel";

const replace = vi.fn();
const refresh = vi.fn();
let search = "upload=1";
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace, refresh }),
  usePathname: () => "/w/org-1/documents",
  useSearchParams: () => new URLSearchParams(search),
}));

const uploadFile = vi.fn();
vi.mock("@/lib/upload", async (original) => ({
  ...(await original<typeof import("@/lib/upload")>()),
  uploadFile: (...args: unknown[]) => uploadFile(...args),
}));

/** What happens when someone picks files in the file chooser. */
function choose(...files: File[]) {
  fireEvent.change(screen.getByLabelText("Choose files to upload"), { target: { files } });
}

function pdf(name: string, size = 100) {
  return new File([new Uint8Array(size)], name, { type: "application/pdf" });
}

describe("UploadPanel", () => {
  beforeEach(() => {
    search = "upload=1";
    replace.mockReset();
    refresh.mockReset();
    uploadFile.mockReset();
  });

  it("is closed unless the URL asks for it", () => {
    search = "";
    render(<UploadPanel orgId="org-1" orgName="Acme" />);

    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("uploads a file and refreshes the list", async () => {
    uploadFile.mockResolvedValue({ ok: true });
    render(<UploadPanel orgId="org-1" orgName="Acme" />);

    choose(pdf("Refund policy.pdf"));

    expect(await screen.findByText("Added. Reading it now.")).toBeTruthy();
    expect(uploadFile).toHaveBeenCalledWith("org-1", expect.any(File), expect.any(Function));
    expect(refresh).toHaveBeenCalled();
  });

  it("stops a file it can't read before uploading it", async () => {
    render(<UploadPanel orgId="org-1" orgName="Acme" />);

    // The file chooser's filter is only a hint. Drag and drop ignores it.
    choose(new File(["MZ"], "virus.exe"));

    expect(await screen.findByText(/Can't read this type/)).toBeTruthy();
    expect(uploadFile).not.toHaveBeenCalled();
  });

  it("shows the API's reason, and a retry only when it could help", async () => {
    uploadFile
      .mockResolvedValueOnce({ ok: false, message: 'Already here as "Policy".', canRetry: false })
      .mockResolvedValueOnce({ ok: false, message: "Couldn't reach Citadel.", canRetry: true })
      .mockResolvedValueOnce({ ok: true });
    render(<UploadPanel orgId="org-1" orgName="Acme" />);

    choose(pdf("copy.pdf"), pdf("flaky.pdf"));

    expect(await screen.findByText('Already here as "Policy".')).toBeTruthy();
    expect(await screen.findByText("Couldn't reach Citadel.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Try copy.pdf again" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Try flaky.pdf again" }));

    expect(await screen.findByText("Added. Reading it now.")).toBeTruthy();
  });

  it("closes by removing ?upload from the URL", async () => {
    render(<UploadPanel orgId="org-1" orgName="Acme" />);

    fireEvent.click(screen.getByRole("button", { name: "Close" }));

    await waitFor(() => expect(replace).toHaveBeenCalledWith("/w/org-1/documents", { scroll: false }));
  });
});