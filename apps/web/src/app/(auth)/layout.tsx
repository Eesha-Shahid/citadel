import { FileText, Lock, Quote, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";

// Shared by /login and /signup: the form on the left, the purple panel on the right.
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-screen bg-white lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
      <div className="flex flex-col px-6 py-8 sm:px-10">
        <div className="flex items-center gap-2">
          <span
            aria-hidden="true"
            className="flex size-7 items-center justify-center rounded-lg bg-gradient-to-b from-[#755DD3] to-[#6B53CC] text-white shadow-[0_0_0_1px_rgba(91,69,184,.55),inset_0_1px_0_rgba(255,255,255,.18)]"
          >
            <Quote size={14} />
          </span>
          <span className="text-[15px] font-semibold tracking-[-0.01em]">Citadel</span>
        </div>
        <main className="flex flex-1 items-center">
          <div className="mx-auto w-full max-w-[360px] py-10">{children}</div>
        </main>
        <footer className="flex items-center justify-between text-[12px] text-faint">
          <span>© 2026 Citadel</span>
          <span className="flex gap-4">
            <a href="#privacy" className="hover:text-ink">Privacy</a>
            <a href="#terms" className="hover:text-ink">Terms</a>
            <a href="#help" className="hover:text-ink">Help</a>
          </span>
        </footer>
      </div>
      <BrandPanel />
    </div>
  );
}

function BrandPanel() {
  return (
    <aside
      aria-label="About Citadel"
      className="grid-tex relative m-3 hidden flex-col justify-between overflow-hidden rounded-2xl bg-violet p-10 text-white lg:flex"
    >
      <div className="flex items-center gap-2 text-[13px] text-white/80">
        <ShieldCheck size={16} aria-hidden="true" />
        Trusted answers for your team
      </div>

      <div className="max-w-[440px]">
        <h2 className="text-[28px] leading-[1.2] font-semibold tracking-[-0.02em]">
          Ask your company&apos;s documents. Every answer shows where it came from.
        </h2>

        <div className="relative mt-10 max-w-[420px]">
          <div className="absolute -bottom-3 left-5 z-10 inline-flex h-6 items-center gap-1 rounded-md bg-mint-soft px-2 text-[12px] font-[480] text-mint shadow-float ring-1 ring-white">
            <ShieldCheck size={13} aria-hidden="true" />
            Fully sourced
          </div>

          <div
            aria-hidden="true"
            className="absolute -top-14 -right-10 w-[220px] rotate-[5deg] rounded-xl bg-white/95 p-3 shadow-float"
          >
            <div className="flex items-center justify-between text-[11px]">
              <span className="font-semibold text-ink">Sources</span>
              <span className="text-faint">2 passages</span>
            </div>
            <div className="mt-2 space-y-1.5">
              <div className="flex items-center gap-1.5">
                <span className="cite !h-3.5 !min-w-3.5 !text-[9px]">1</span>
                <span className="h-1.5 w-24 rounded bg-[#ECECF0]" />
              </div>
              <div className="flex items-center gap-1.5">
                <span className="cite !h-3.5 !min-w-3.5 !text-[9px]">2</span>
                <span className="h-1.5 w-16 rounded bg-[#ECECF0]" />
              </div>
            </div>
          </div>

          <div className="relative rounded-xl bg-white p-5 text-ink shadow-float">
            <div className="flex items-center gap-2">
              <span
                aria-hidden="true"
                className="flex size-5 items-center justify-center rounded-full bg-ink text-[10px] font-semibold text-white"
              >
                SK
              </span>
              <p className="text-[13px] font-[480]">Can contractors work remotely?</p>
            </div>
            <p className="mt-3 text-[14px] leading-[1.6]">
              Yes, for up to 3 days a week, with their{" "}
              <span className="whitespace-nowrap">
                manager&apos;s approval.<span className="cite is-active">1</span>
              </span>
            </p>
            <div className="mt-3 rounded-lg border border-violet-line bg-violet-soft/60 p-2.5">
              <div className="flex items-center gap-1.5 text-[12px]">
                <FileText size={13} className="text-muted" aria-hidden="true" />
                <span className="font-[480]">Employee handbook 2026</span>
                <span className="text-muted">page 31</span>
              </div>
              <p className="mt-1 text-[12px] leading-[1.5] text-muted">
                Contractors may work remotely <mark className="hl on">up to three days per week</mark> when approved by
                their line manager.
              </p>
            </div>
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2 text-[12px] text-white/70">
        <Lock size={14} aria-hidden="true" />
        Each workspace&apos;s documents stay private to that workspace.
      </div>
    </aside>
  );
}
