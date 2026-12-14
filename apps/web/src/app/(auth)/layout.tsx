import type { ReactNode } from "react";

// Shared by /login and /signup: the form on the left, the purple panel on the right.
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-screen bg-white lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
      <div className="flex flex-col px-6 py-6 sm:px-10">
        <Logo />
        <main className="flex flex-1 items-center justify-center py-10">
          <div className="w-full max-w-[360px]">{children}</div>
        </main>
        <footer className="flex items-center justify-between text-[12px] text-faint">
          <span>© 2026 Citadel</span>
          <span className="flex gap-4">
            <a href="#" className="hover:text-ink">Privacy</a>
            <a href="#" className="hover:text-ink">Terms</a>
          </span>
        </footer>
      </div>
      <BrandPanel />
    </div>
  );
}

function Logo() {
  return (
    <div className="flex items-center gap-2">
      <span className="flex size-7 items-center justify-center rounded-lg bg-violet text-[13px] font-semibold text-white">
        C
      </span>
      <span className="text-[14px] font-semibold">Citadel</span>
    </div>
  );
}

function BrandPanel() {
  return (
    <aside className="relative m-3 hidden overflow-hidden rounded-3xl bg-gradient-to-br from-[#7B64D9] to-[#5B45B8] p-10 text-white lg:flex lg:flex-col">
      <p className="text-[12.5px] text-white/75">Trusted answers for your team</p>
      <div className="flex flex-1 flex-col justify-center">
        <h2 className="max-w-[440px] text-[30px] leading-[1.2] font-semibold tracking-[-0.02em]">
          Ask your company&apos;s documents. Every answer shows where it came from.
        </h2>
        <div className="mt-8 max-w-[400px] rounded-2xl bg-white p-4 text-ink shadow-[0_24px_60px_-20px_rgba(20,10,60,0.5)]">
          <p className="text-[13px] font-medium">Can contractors work remotely?</p>
          <p className="mt-2 text-[13px] leading-[1.6] text-[#3A3944]">
            Yes, for up to 3 days a week, with their manager&apos;s approval.
            <span className="ml-1 rounded bg-violet-soft px-1 text-[11px] text-violet-deep">1</span>
          </p>
          <div className="mt-3 rounded-xl border border-line bg-[#FBFBFC] p-3 text-[12px] text-muted">
            <p className="font-medium text-ink">Employee handbook 2026, page 31</p>
            <p className="mt-1">
              Contractors may work remotely{" "}
              <mark className="rounded bg-violet-soft px-0.5 text-violet-deep">up to three days per week</mark> when
              approved by their line manager.
            </p>
          </div>
        </div>
      </div>
      <p className="text-[12.5px] text-white/75">Each workspace&apos;s documents stay private to that workspace.</p>
    </aside>
  );
}
