type StrengthMeterProps = {
  /** 0 = nothing typed yet, 1 = weak, 2 = fair, 3 = good, 4 = strong. */
  score: 0 | 1 | 2 | 3 | 4;
  /** One word, like "Fair". */
  label: string;
  /** What would make it stronger. */
  hint?: string;
  id?: string;
};

const BAR = ["", "bg-coral", "bg-amber", "bg-mint", "bg-mint"];
const TEXT = ["", "text-coral", "text-amber", "text-mint", "text-mint"];

/** Four little bars under a password field, plus one line of advice. */
export function StrengthMeter({ score, label, hint, id }: StrengthMeterProps) {
  if (score === 0) return null;
  return (
    <div>
      <div className="mt-2 flex gap-1" aria-hidden="true">
        {[1, 2, 3, 4].map((step) => (
          <span key={step} className={`h-1 flex-1 rounded-full transition-colors ${step <= score ? BAR[score] : "bg-line"}`} />
        ))}
      </div>
      <p id={id} aria-live="polite" className="mt-1.5 text-[12px] text-muted">
        <span className={`font-[480] ${TEXT[score]}`}>{label}.</span>
        {hint && ` ${hint}`}
      </p>
    </div>
  );
}
