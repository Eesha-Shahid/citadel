"use client";

import { CircleCheck, RotateCw, TriangleAlert, Upload } from "lucide-react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Sheet } from "@/components/ui/sheet";
import { ACCEPTED, checkFile, MAX_UPLOAD_MB, uploadFile } from "@/lib/upload";

type Item = {
  id: number;
  file: File;
  state: "waiting" | "uploading" | "added" | "failed";
  progress: number; // 0 to 1
  message?: string;
  canRetry?: boolean;
};

let nextId = 0;

/**
 * The "Add documents" panel. It's open when the URL has ?upload=1, so any link
 * can open it (the header button, the empty state) and Back closes it.
 */
export function UploadPanel({ orgId, orgName }: { orgId: string; orgName: string }) {
  const router = useRouter();
  const pathname = usePathname();
  const open = useSearchParams().get("upload") === "1";
  const [items, setItems] = useState<Item[]>([]);
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const close = useCallback(() => {
    router.replace(pathname, { scroll: false });
    // Keep failures visible if they open it again; clear the rest.
    setItems((all) => all.filter((item) => item.state === "failed"));
  }, [router, pathname]);

  function update(id: number, changes: Partial<Item>) {
    setItems((all) => all.map((item) => (item.id === id ? { ...item, ...changes } : item)));
  }

  async function send(item: Item) {
    update(item.id, { state: "uploading", progress: 0, message: undefined });
    const result = await uploadFile(orgId, item.file, (progress) => update(item.id, { progress }));
    if (result.ok) {
      update(item.id, { state: "added", progress: 1 });
      // Ask the server for the list again, so the new document shows up behind the panel.
      router.refresh();
    } else {
      update(item.id, { state: "failed", message: result.message, canRetry: result.canRetry });
    }
  }

  async function addFiles(files: FileList | File[]) {
    const fresh: Item[] = Array.from(files).map((file) => {
      const problem = checkFile(file);
      return problem
        ? { id: nextId++, file, state: "failed", progress: 0, message: problem, canRetry: false }
        : { id: nextId++, file, state: "waiting", progress: 0 };
    });
    setItems((all) => [...fresh, ...all]);
    // One at a time keeps the progress honest and the server calm.
    for (const item of fresh) {
      if (item.state === "waiting") await send(item);
    }
  }

  const busy = items.some((item) => item.state === "uploading" || item.state === "waiting");

  return (
    <Sheet
      open={open}
      onClose={close}
      title="Add documents"
      description="Citadel reads each file and makes it searchable. Big files take a minute."
      footer={
        <div className="flex items-center gap-3">
          <p className="flex-1 text-[13px] text-muted">Only people in {orgName} can see these.</p>
          {/* Closing doesn't stop uploads. They finish in the background. */}
          <Button type="button" variant={busy ? "secondary" : "primary"} onClick={close}>
            {busy ? "Close" : "Done"}
          </Button>
        </div>
      }
    >
      <div
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          void addFiles(event.dataTransfer.files);
        }}
        className={`flex flex-col items-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition ${
          dragging ? "border-violet bg-violet-soft" : "border-line-strong bg-[#FAFAFB]"
        }`}
      >
        <span className="flex size-10 items-center justify-center rounded-full bg-white text-violet shadow-[0_1px_2px_rgba(28,27,34,.08)]">
          <Upload size={18} aria-hidden="true" />
        </span>
        <p className="mt-3 text-[14px] font-medium">Drop files here</p>
        <p className="mt-1 text-[13px] text-muted">
          PDF, Word, text or Markdown, up to {MAX_UPLOAD_MB} MB each
        </p>
        <button
          type="button"
          onClick={() => input.current?.click()}
          className="mt-4 h-9 rounded-lg border border-line bg-white px-3.5 text-[13.5px] font-medium hover:border-line-strong focus-visible:outline-2 focus-visible:outline-violet"
        >
          Choose files
        </button>
        <input
          ref={input}
          type="file"
          multiple
          accept={ACCEPTED.join(",")}
          className="hidden"
          aria-label="Choose files to upload"
          onChange={(event) => {
            if (event.target.files) void addFiles(event.target.files);
            event.target.value = ""; // so choosing the same file again still works
          }}
        />
      </div>

      {items.length > 0 && (
        <ul className="mt-5 divide-y divide-line rounded-xl border border-line" aria-live="polite">
          {items.map((item) => (
            <li key={item.id} className="flex items-center gap-3 px-4 py-3">
              <div className="min-w-0 flex-1">
                <p className="truncate text-[14px] font-medium">{item.file.name}</p>
                <ItemStatus item={item} />
              </div>
              {item.state === "failed" && item.canRetry && (
                <button
                  type="button"
                  onClick={() => void send(item)}
                  aria-label={`Try ${item.file.name} again`}
                  title="Try again"
                  className="flex size-9 items-center justify-center rounded-lg text-muted hover:bg-rail focus-visible:outline-2 focus-visible:outline-violet"
                >
                  <RotateCw size={15} aria-hidden="true" />
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </Sheet>
  );
}

function ItemStatus({ item }: { item: Item }) {
  if (item.state === "waiting") return <p className="text-[13px] text-faint">Waiting</p>;
  if (item.state === "uploading") {
    const percent = Math.round(item.progress * 100);
    return (
      <div className="mt-1.5 flex items-center gap-2.5">
        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-[#EDEDF1]">
          <div className="h-full rounded-full bg-violet transition-[width]" style={{ width: `${percent}%` }} />
        </div>
        {/* All bytes sent, but the server is still saving it. 100% would look stuck. */}
        <span className="num w-14 text-right text-[12px] text-muted">
          {percent < 100 ? `${percent}%` : "Saving..."}
        </span>
      </div>
    );
  }
  if (item.state === "added") {
    return (
      <p className="flex items-center gap-1.5 text-[13px] text-muted">
        <CircleCheck size={14} className="text-mint" aria-hidden="true" />
        Added. Reading it now.
      </p>
    );
  }
  return (
    <p className="flex items-start gap-1.5 text-[13px] text-coral">
      <TriangleAlert size={14} className="mt-[3px] shrink-0" aria-hidden="true" />
      {item.message}
    </p>
  );
}