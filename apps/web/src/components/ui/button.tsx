import type { ButtonHTMLAttributes } from "react";

type Variant = "primary" | "secondary";

const styles: Record<Variant, string> = {
  primary:
    "bg-gradient-to-b from-[#755DD3] to-[#6B53CC] text-white shadow-[0_0_0_1px_rgba(91,69,184,.55),inset_0_1px_0_rgba(255,255,255,.18),0_1px_2px_rgba(91,69,184,.18)] hover:from-[#6E56CF] hover:to-[#644CC4]",
  secondary:
    "bg-white text-[#2C2B33] border border-[#E8E8EC] shadow-[0_1px_1px_rgba(28,27,34,.03)] hover:border-[#DCDCE2] hover:bg-[#FAFAFB]",
};

/** Button looks for things that aren't buttons, like a link that opens a panel. */
export function buttonClass(variant: Variant = "primary", className = ""): string {
  return `inline-flex h-9 items-center justify-center gap-2 rounded-lg px-3.5 text-[13.5px] font-[480] transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-70 ${styles[variant]} ${className}`;
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  /** Shows a small spinner and stops double clicks, but keeps the label. */
  loading?: boolean;
};

export function Button({
  variant = "primary",
  loading = false,
  className = "",
  children,
  disabled,
  ...props
}: ButtonProps) {
  return (
    <button
      {...props}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={buttonClass(variant, className)}
    >
      {loading && (
        <span
          aria-hidden="true"
          className="size-3.5 animate-spin rounded-full border-2 border-current border-r-transparent"
        />
      )}
      {children}
    </button>
  );
}
