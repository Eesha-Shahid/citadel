import { Check } from "lucide-react";
import type { InputHTMLAttributes } from "react";

type CheckboxProps = Omit<InputHTMLAttributes<HTMLInputElement>, "type"> & { label: string };

/** A checkbox in the Citadel style. The real input stays in the page for keyboards and screen readers. */
export function Checkbox({ label, className = "", ...props }: CheckboxProps) {
  return (
    <label className={`group inline-flex cursor-pointer items-center gap-2 text-[13px] text-muted select-none ${className}`}>
      <span className="relative flex size-4 items-center justify-center">
        <input
          type="checkbox"
          {...props}
          className="peer size-4 cursor-pointer appearance-none rounded-[5px] border border-line-strong bg-white transition checked:border-violet checked:bg-violet focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet"
        />
        <Check
          size={11}
          strokeWidth={3}
          aria-hidden="true"
          className="pointer-events-none absolute text-white opacity-0 peer-checked:opacity-100"
        />
      </span>
      {label}
    </label>
  );
}
