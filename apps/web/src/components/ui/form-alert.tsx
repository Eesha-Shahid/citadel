import { CircleAlert, WifiOff } from "lucide-react";
import type { ReactNode } from "react";

type FormAlertProps = {
  title: string;
  /** One short sentence on what to do next. */
  hint?: string;
  /** "offline" swaps the icon for a no-connection one. */
  kind?: "error" | "offline";
  /** An optional link or button under the hint, like "Sign in instead". */
  action?: ReactNode;
};

/** A calm message above a form, for problems that aren't about one field. */
export function FormAlert({ title, hint, kind = "error", action }: FormAlertProps) {
  const Icon = kind === "offline" ? WifiOff : CircleAlert;
  return (
    <div role="alert" className="flex gap-3 rounded-xl border border-[#EFDCDD] bg-[#FDF8F8] px-3.5 py-3">
      <span className="mt-px flex size-6 shrink-0 items-center justify-center rounded-full bg-coral-soft text-coral ring-1 ring-[#EFDCDD]">
        <Icon size={13} aria-hidden="true" />
      </span>
      <div className="min-w-0">
        <p className="text-[13px] font-[480] text-ink">{title}</p>
        {hint && <p className="mt-0.5 text-[12.5px] leading-[1.5] text-muted">{hint}</p>}
        {action && <div className="mt-2 text-[12.5px]">{action}</div>}
      </div>
    </div>
  );
}
