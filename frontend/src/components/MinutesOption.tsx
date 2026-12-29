import { useId, useState } from "react";
import { useI18n } from "@/lib/i18n";
import { MINUTES } from "@/lib/plate";
import { FIELD } from "@/lib/printerModels";

/** Whether to do something, and for how many minutes: 0 for not at all. */
export function MinutesOption({
  label,
  hint,
  minutes,
  atFirst,
  disabled,
  onChange,
}: {
  label: string;
  hint: string;
  minutes: number;
  /** For how long, once it is ticked. */
  atFirst: number;
  disabled?: boolean;
  onChange: (minutes: number) => void;
}) {
  const { t } = useI18n();
  const field = useId();
  const said = useId();
  // Ticked again, it is for as long as it was.
  const [last, setLast] = useState(atFirst);
  const choose = (count: number) => {
    if (disabled) return;
    if (count > 0) setLast(count);
    onChange(count);
  };
  // A length that was set in the configuration file may be another one.
  const offered = [...new Set([...MINUTES, minutes || last])].sort(
    (one, other) => one - other,
  );
  return (
    <div className="grid gap-3">
      <div>
        <label className="flex items-start gap-3 font-medium">
          <input
            type="checkbox"
            checked={minutes > 0}
            aria-describedby={said}
            aria-disabled={disabled}
            onChange={(event) => choose(event.target.checked ? last : 0)}
            className="mt-0.5 h-5 w-5 shrink-0 accent-signal-ink ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 aria-disabled:opacity-50"
          />
          <span className="min-w-0">{label}</span>
        </label>
        <p id={said} className="pl-8 text-sm text-muted-foreground">
          {hint}
        </p>
      </div>
      {minutes > 0 && (
        <div className="flex flex-wrap items-center gap-3 pl-8">
          <label htmlFor={field}>{t("plate.minutes")}</label>
          <select
            id={field}
            value={minutes}
            aria-disabled={disabled}
            onChange={(event) => choose(Number(event.target.value))}
            className={`${FIELD} w-auto`}
          >
            {offered.map((count) => (
              <option key={count} value={count}>
                {t(count === 1 ? "plate.minute" : "plate.count", { count })}
              </option>
            ))}
          </select>
        </div>
      )}
    </div>
  );
}
