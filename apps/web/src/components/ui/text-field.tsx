import { Check, CircleAlert } from "lucide-react";
import type { InputHTMLAttributes, ReactNode } from "react";

export type TextFieldProps = InputHTMLAttributes<HTMLInputElement> & {
  id: string;
  label: string;
  /** Shown under the field in red. Pass nothing when the field is fine. */
  error?: string;
  /** Something small on the right of the label, like a "Forgot?" link. */
  labelExtra?: ReactNode;
  /** Something inside the field on the right, like a show-password button. */
  trailing?: ReactNode;
  /** Shows a small green check when the value looks right. */
  valid?: boolean;
};

export function TextField({
  id,
  label,
  error,
  labelExtra,
  trailing,
  valid = false,
  className = "",
  "aria-describedby": describedBy,
  ...props
}: TextFieldProps) {
  const errorId = `${id}-error`;
  // Screen readers read these after the label: the error first, then any extra help.
  const describedByIds = [error ? errorId : null, describedBy].filter(Boolean).join(" ") || undefined;
  const end =
    trailing ?? (valid && !error ? <Check size={16} aria-label="Looks good" className="mr-2 text-mint" /> : null);
  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between">
        <label htmlFor={id} className="text-[13px] font-[480]">
          {label}
        </label>
        {labelExtra}
      </div>
      <div className="relative">
        <input
          id={id}
          {...props}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedByIds}
          className={`h-9 w-full rounded-lg border bg-white px-3 text-[14px] shadow-[0_1px_2px_rgba(28,27,34,.03)] outline-none transition placeholder:text-faint focus:border-violet focus:shadow-[0_0_0_3px_#F1EEFE] ${
            error
              ? "border-coral focus:shadow-[0_0_0_3px_#FAF0F0]"
              : valid
                ? "border-[#D6E8E0]"
                : "border-line hover:border-line-strong"
          } ${end ? "pr-10" : ""} ${className}`}
        />
        {end && <div className="absolute inset-y-0 right-1 flex items-center">{end}</div>}
      </div>
      {error && (
        <p id={errorId} role="alert" className="mt-1.5 flex items-center gap-1 text-[12px] text-coral">
          <CircleAlert size={13} aria-hidden="true" className="shrink-0" />
          {error}
        </p>
      )}
    </div>
  );
}
